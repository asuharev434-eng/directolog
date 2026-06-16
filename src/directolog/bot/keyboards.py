from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def media_plan_keyboard(project_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="Approve", callback_data=f"plan:approve:{project_id}"),
                InlineKeyboardButton(text="Revise", callback_data=f"plan:revise:{project_id}"),
                InlineKeyboardButton(text="Cancel", callback_data=f"plan:cancel:{project_id}"),
            ]
        ]
    )


def approval_keyboard(approval_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Approve action", callback_data=f"approval:approve:{approval_id}"
                ),
                InlineKeyboardButton(text="Reject", callback_data=f"approval:reject:{approval_id}"),
            ]
        ]
    )
