import sqlalchemy as sa
from alembic import op

revision = "0002_branding"
down_revision = "0001_auth"
branch_labels = None
depends_on = None


def upgrade() -> None:
    table = op.create_table(
        "platform_branding",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(100), nullable=True),
        sa.Column("logo_url", sa.String(500), nullable=True),
        sa.Column("favicon_url", sa.String(500), nullable=True),
        sa.Column("primary_color", sa.String(7), nullable=False),
        sa.Column("description", sa.String(300), nullable=False),
        sa.Column("seo_title", sa.String(120), nullable=True),
        sa.Column("contact_email", sa.String(254), nullable=True),
        sa.Column("media_enabled", sa.Boolean(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "updated_by",
            sa.Uuid(),
            sa.ForeignKey("accounts.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.CheckConstraint("id = 1", name="ck_platform_branding_singleton"),
    )
    op.execute(
        table.insert().values(
            id=1,
            primary_color="#a43b54",
            description="Интерактивные открытки и приглашения",
            media_enabled=True,
            revision=1,
            updated_at=sa.func.now(),
        )
    )


def downgrade() -> None:
    op.drop_table("platform_branding")
