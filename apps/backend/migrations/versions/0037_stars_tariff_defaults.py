"""Replace untouched Stars placeholders with editable, disabled draft tariffs."""

import sqlalchemy as sa
from alembic import op

revision = "0037_stars_tariff_defaults"
down_revision = "0036_admin_telegram_link"
branch_labels = None
depends_on = None

DEFAULTS = (
    ("publication", "Publication", "Публикация открытки", 200),
    ("edit", "Additional edit", "Одна правка открытки", 50),
    ("extend30", "Extension 30 days", "Продление на 30 дней + 1 правка", 200),
    ("extend90", "Extension 90 days", "Продление на 90 дней + 2 правки", 450),
    ("extend365", "Extension 365 days", "Продление на 365 дней + 4 правки", 750),
)


def upgrade() -> None:
    table = sa.table(
        "stars_tariffs",
        sa.column("product", sa.String()),
        sa.column("label", sa.String()),
        sa.column("amount_xtr", sa.Integer()),
        sa.column("enabled", sa.Boolean()),
        sa.column("revision", sa.Integer()),
    )
    for product, old_label, label, amount in DEFAULTS:
        op.execute(
            table.update()
            .where(
                table.c.product == product,
                table.c.label == old_label,
                table.c.amount_xtr == 1,
                table.c.enabled.is_(False),
                table.c.revision == 1,
            )
            .values(label=label, amount_xtr=amount, revision=2)
        )


def downgrade() -> None:
    # Preserve any operator edits. Only revert untouched disabled defaults.
    table = sa.table(
        "stars_tariffs",
        sa.column("product", sa.String()),
        sa.column("label", sa.String()),
        sa.column("amount_xtr", sa.Integer()),
        sa.column("enabled", sa.Boolean()),
        sa.column("revision", sa.Integer()),
    )
    for product, old_label, label, amount in DEFAULTS:
        op.execute(
            table.update()
            .where(
                table.c.product == product,
                table.c.label == label,
                table.c.amount_xtr == amount,
                table.c.enabled.is_(False),
                table.c.revision == 2,
            )
            .values(label=old_label, amount_xtr=1, revision=1)
        )
