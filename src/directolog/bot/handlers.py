from __future__ import annotations

from decimal import Decimal, InvalidOperation

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from pydantic import ValidationError

from directolog.agents.orchestrator import DirectologOrchestrator
from directolog.bot.formatters import format_approval, format_media_plan, format_site_analysis
from directolog.bot.keyboards import approval_keyboard, media_plan_keyboard
from directolog.db.models import ApprovalQueue, Project
from directolog.db.session import session_scope
from directolog.schemas.agents import MediaPlan, MediaPlanRequest, SiteAnalysis
from directolog.services.actions import ActionService
from directolog.services.media_plan_actions import proposed_actions_from_media_plan
from directolog.services.projects import ProjectService
from directolog.services.site_analyzer import SiteAnalyzer

router = Router()


class NewProject(StatesGroup):
    site_url = State()
    region = State()
    budget = State()
    goal = State()
    target_cpa = State()
    forbidden_topics = State()
    geography = State()
    yandex_token = State()
    yandex_client_login = State()
    metrika_counter = State()


@router.message(Command("start"))
async def start(message: Message) -> None:
    if message.from_user is None:
        return
    with session_scope() as session:
        ProjectService(session).get_or_create_user(
            telegram_id=message.from_user.id,
            username=message.from_user.username,
        )
    await message.answer("Directolog MVP is ready. Send /new to create a Yandex Direct media plan.")


@router.message(Command("new"))
async def new_project(message: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(NewProject.site_url)
    await message.answer("Send the site URL.")


@router.message(NewProject.site_url)
async def collect_site(message: Message, state: FSMContext) -> None:
    url = (message.text or "").strip()
    if not url:
        await message.answer("Send a valid site URL.")
        return
    await message.answer("Analyzing site. This can take up to a minute.")
    analysis = await SiteAnalyzer().analyze(url)
    await state.update_data(site_url=url, site_analysis=analysis.model_dump(mode="json"))
    await state.set_state(NewProject.region)
    await message.answer(format_site_analysis(analysis))
    await message.answer("Region for campaign targeting?")


@router.message(NewProject.region)
async def collect_region(message: Message, state: FSMContext) -> None:
    await state.update_data(region=(message.text or "").strip())
    await state.set_state(NewProject.budget)
    await message.answer("Monthly budget in RUB?")


@router.message(NewProject.budget)
async def collect_budget(message: Message, state: FSMContext) -> None:
    try:
        budget = float(Decimal((message.text or "").replace(" ", "").replace(",", ".")))
    except (InvalidOperation, ValueError):
        await message.answer("Send budget as a number, for example 90000.")
        return
    await state.update_data(monthly_budget=budget)
    await state.set_state(NewProject.goal)
    await message.answer("Goal: leads, sales, or calls?")


@router.message(NewProject.goal)
async def collect_goal(message: Message, state: FSMContext) -> None:
    await state.update_data(goal=(message.text or "").strip())
    await state.set_state(NewProject.target_cpa)
    await message.answer("Target CPA in RUB? Send '-' if unknown.")


@router.message(NewProject.target_cpa)
async def collect_target_cpa(message: Message, state: FSMContext) -> None:
    text = (message.text or "").strip()
    target_cpa = None
    if text and text != "-":
        try:
            target_cpa = float(Decimal(text.replace(" ", "").replace(",", ".")))
        except (InvalidOperation, ValueError):
            await message.answer("Send target CPA as a number or '-'.")
            return
    await state.update_data(target_cpa=target_cpa)
    await state.set_state(NewProject.forbidden_topics)
    await message.answer("Forbidden topics/words? Send '-' if none.")


@router.message(NewProject.forbidden_topics)
async def collect_forbidden(message: Message, state: FSMContext) -> None:
    text = (message.text or "").strip()
    await state.update_data(forbidden_topics=None if text == "-" else text)
    await state.set_state(NewProject.geography)
    await message.answer("Geography details? Example: Moscow and Moscow region.")


@router.message(NewProject.geography)
async def collect_geography(message: Message, state: FSMContext) -> None:
    await state.update_data(geography=(message.text or "").strip())
    await state.set_state(NewProject.yandex_token)
    await message.answer(
        "Yandex OAuth token for Direct/Metrica? Send '-' for recommendation-only mode."
    )


@router.message(NewProject.yandex_token)
async def collect_yandex_token(message: Message, state: FSMContext) -> None:
    text = (message.text or "").strip()
    await state.update_data(yandex_token=None if text == "-" else text)
    if text == "-":
        await create_plan(message, state)
        return
    await state.set_state(NewProject.yandex_client_login)
    await message.answer("Yandex Client-Login? Send '-' if not needed.")


@router.message(NewProject.yandex_client_login)
async def collect_client_login(message: Message, state: FSMContext) -> None:
    text = (message.text or "").strip()
    await state.update_data(yandex_client_login=None if text == "-" else text)
    await state.set_state(NewProject.metrika_counter)
    await message.answer("Yandex Metrica counter id? Send '-' if not connected.")


@router.message(NewProject.metrika_counter)
async def collect_metrika_counter(message: Message, state: FSMContext) -> None:
    text = (message.text or "").strip()
    await state.update_data(metrika_counter=None if text == "-" else text)
    await create_plan(message, state)


async def create_plan(message: Message, state: FSMContext) -> None:
    if message.from_user is None:
        return
    data = await state.get_data()
    try:
        request = MediaPlanRequest(
            site_url=data["site_url"],
            site_analysis=SiteAnalysis.model_validate(data["site_analysis"]),
            region=data["region"],
            geography=data["geography"],
            monthly_budget=data["monthly_budget"],
            goal=data["goal"],
            target_cpa=data.get("target_cpa"),
            forbidden_topics=data.get("forbidden_topics"),
        )
    except (KeyError, ValidationError) as exc:
        await message.answer(f"Cannot create media plan: {exc}")
        await state.clear()
        return

    media_plan = await DirectologOrchestrator().build_media_plan(request)
    with session_scope() as session:
        service = ProjectService(session)
        user = service.get_or_create_user(
            telegram_id=message.from_user.id,
            username=message.from_user.username,
        )
        project = service.create_project_from_request(user, request, media_plan)
        if data.get("yandex_token"):
            service.save_yandex_credentials(
                project_id=project.id,
                token=data["yandex_token"],
                client_login=data.get("yandex_client_login"),
                metrika_counter_id=data.get("metrika_counter"),
            )
        project_id = project.id
    await state.clear()
    await message.answer(
        format_media_plan(media_plan), reply_markup=media_plan_keyboard(project_id)
    )


@router.callback_query(F.data.startswith("plan:"))
async def handle_plan_callback(callback: CallbackQuery) -> None:
    if callback.data is None or callback.message is None:
        return
    _, action, project_id_text = callback.data.split(":", maxsplit=2)
    project_id = int(project_id_text)

    with session_scope() as session:
        project = session.get(Project, project_id)
        if project is None:
            await callback.answer("Project not found.", show_alert=True)
            return
        if action == "cancel":
            project.status = "cancelled"
            await callback.message.answer("Project cancelled.")
            await callback.answer()
            return
        if action == "revise":
            await callback.message.answer("Send /new to create a revised plan.")
            await callback.answer()
            return

        media_plan = MediaPlan.model_validate(project.media_plan)
        results = ActionService(session).record_and_route(
            proposed_actions_from_media_plan(project.id, media_plan)
        )
        credential_count = len(project.credentials)
        pending = (
            session.query(ApprovalQueue)
            .filter(ApprovalQueue.project_id == project.id, ApprovalQueue.status == "pending")
            .order_by(ApprovalQueue.id.asc())
            .all()
        )
        project.status = "active" if credential_count else "recommendation_only"

    auto_count = sum(1 for result in results if result.decision.value == "auto_apply")
    await callback.message.answer(
        f"Plan approved. Auto-applicable actions: {auto_count}. "
        f"Pending approvals: {len(pending)}. "
        f"Mode: {'Direct API enabled' if credential_count else 'recommendation only'}."
    )
    for approval in pending[:10]:
        await callback.message.answer(
            format_approval(approval), reply_markup=approval_keyboard(approval.id)
        )
    await callback.answer()


@router.callback_query(F.data.startswith("approval:"))
async def handle_approval_callback(callback: CallbackQuery) -> None:
    if callback.data is None or callback.message is None:
        return
    _, action, approval_id_text = callback.data.split(":", maxsplit=2)
    approval_id = int(approval_id_text)
    with session_scope() as session:
        service = ActionService(session)
        try:
            approval = (
                service.approve(approval_id) if action == "approve" else service.reject(approval_id)
            )
        except ValueError:
            await callback.answer("Approval not found.", show_alert=True)
            return
    await callback.message.answer(f"Approval #{approval.id}: {approval.status}.")
    await callback.answer()
