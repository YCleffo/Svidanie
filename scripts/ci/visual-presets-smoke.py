"""Private visual presets: owner isolation and retry-safe writes on a disposable DB."""

import asyncio
from uuid import uuid4

from fastapi import Response
from sqlalchemy import select

from app.auth.router import sessions
from app.catalog.contracts import TemplateContent
from app.catalog.models import Template, TemplateVersion
from app.config import settings
from app.db import engine
from app.identity.models import Creator
from app.identity.router import CreatorView
from app.invitations.presets import (
    PresetSettings,
    VisualPreset,
    delete_preset,
    list_presets,
    save_preset,
)


async def main() -> None:
    assert settings.deployment_mode == "local"
    assert settings.payment_mode == "mock" and settings.payment_test_guard == "isolated-ci-only"
    owner_id, other_id = uuid4(), uuid4()
    async with sessions() as db, db.begin():
        for ident in (owner_id, other_id):
            db.add(
                Creator(
                    id=ident, telegram_id=int(ident.hex[:13], 16), display_name="Preset fixture"
                )
            )
        template = await db.get(Template, "meeting")
        assert template is not None and template.published_version is not None
        version = await db.get(TemplateVersion, (template.id, template.published_version))
        assert version is not None
        content = TemplateContent.model_validate(version.content)
    owner = CreatorView(id=owner_id, display_name="Fixture", username=None)
    other = CreatorView(id=other_id, display_name="Other", username=None)
    ident = uuid4()
    payload = PresetSettings(
        name="Design",
        template_id="meeting",
        theme=content.default_theme,
        background=content.background.default,
        opening_effect="hearts",
    )
    await asyncio.gather(
        save_preset(ident, payload, owner, Response()),
        save_preset(ident, payload, owner, Response()),
    )
    rows = await list_presets(owner, Response())
    assert len(rows) == 1 and rows[0].id == ident and rows[0].name == "Design"
    assert await list_presets(other, Response()) == []
    await delete_preset(ident, other, Response())
    assert len(await list_presets(owner, Response())) == 1
    await save_preset(ident, payload.model_copy(update={"name": "Other design"}), other, Response())
    assert (await list_presets(owner, Response()))[0].name == "Design"
    assert (await list_presets(other, Response()))[0].name == "Other design"
    await save_preset(ident, payload.model_copy(update={"name": "Renamed"}), owner, Response())
    assert (await list_presets(owner, Response()))[0].name == "Renamed"
    await delete_preset(ident, owner, Response())
    assert await list_presets(owner, Response()) == []
    async with sessions() as db, db.begin():
        creator = await db.get(Creator, other_id)
        assert creator is not None
        await db.delete(creator)
    async with sessions() as db:
        assert (
            await db.scalar(select(VisualPreset.id).where(VisualPreset.creator_id == other_id))
            is None
        )
    await engine.dispose()
    print("R6_PRESET_PASS: retry, ownership, rename, delete, account cascade")


if __name__ == "__main__":
    asyncio.run(main())
