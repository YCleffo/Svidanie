from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Slug = Annotated[str, Field(min_length=1, max_length=64, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")]
BaseTheme = Literal[
    "rose", "sage", "cream", "midnight", "lavender", "peach", "navy", "olive", "berry"
]
VividTheme = Literal[
    "rose-vivid",
    "sage-vivid",
    "cream-vivid",
    "midnight-vivid",
    "lavender-vivid",
    "peach-vivid",
    "navy-vivid",
    "olive-vivid",
    "berry-vivid",
]
Theme = Literal[
    "rose",
    "sage",
    "cream",
    "midnight",
    "lavender",
    "peach",
    "navy",
    "olive",
    "berry",
    "rose-vivid",
    "sage-vivid",
    "cream-vivid",
    "midnight-vivid",
    "lavender-vivid",
    "peach-vivid",
    "navy-vivid",
    "olive-vivid",
    "berry-vivid",
]


def theme_allowed(theme: Theme, available: list[BaseTheme]) -> bool:
    return theme.removesuffix("-vivid") in available


Choice = Literal["date", "time", "place", "food", "drinks", "activity"]
Icon = Literal["heart", "gift", "flower"]
Animation = Literal["none", "fade", "unfold", "celebrate", "bloom"]
Effect = Literal[
    "none",
    "snow",
    "hearts",
    "petals",
    "flowers",
    "confetti",
    "balloons",
    "stars",
    "sparkles",
    "bubbles",
    "autumn",
    "fireflies",
]
Palette = Literal[
    "auto",
    "pastel",
    "warm",
    "cool",
    "gold",
    "rainbow",
    "pastel-vivid",
    "warm-vivid",
    "cool-vivid",
    "gold-vivid",
    "rainbow-vivid",
]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Background(Contract):
    effect: Effect = "none"
    density: int = Field(default=2, ge=1, le=3, strict=True)
    speed: int = Field(default=2, ge=1, le=3, strict=True)
    opacity: int = Field(default=50, ge=20, le=80, strict=True)
    palette: Palette = "auto"


class BackgroundPolicy(Contract):
    effects: list[Effect] = Field(default_factory=lambda: ["none"], min_length=1, max_length=12)
    default: Background = Field(default_factory=Background)
    max_density: int = Field(default=3, ge=1, le=3, strict=True)
    max_speed: int = Field(default=3, ge=1, le=3, strict=True)
    max_opacity: int = Field(default=80, ge=20, le=80, strict=True)

    def allows(self, value: Background) -> bool:
        return (
            value.effect in self.effects
            and value.density <= self.max_density
            and value.speed <= self.max_speed
            and value.opacity <= self.max_opacity
        )

    @model_validator(mode="after")
    def validate_policy(self) -> "BackgroundPolicy":
        if (
            len(set(self.effects)) != len(self.effects)
            or "none" not in self.effects
            or not self.allows(self.default)
        ):
            raise ValueError("Invalid background policy")
        return self


class CategoryContent(Contract):
    label: str = Field(min_length=1, max_length=80)
    description: str = Field(min_length=1, max_length=200)
    icon: Icon
    enabled: bool = True
    sort_order: int = Field(default=0, ge=0, le=10000)


class CategoryCreate(CategoryContent):
    id: Slug


class CategoryUpdate(CategoryContent):
    revision: int = Field(ge=1)


class CategoryView(CategoryCreate):
    revision: int


class TemplateContent(Contract):
    label: str = Field(min_length=1, max_length=80)
    title: str = Field(min_length=1, max_length=120)
    message: str = Field(min_length=1, max_length=240)
    themes: list[BaseTheme] = Field(min_length=1, max_length=9)
    default_theme: BaseTheme
    mode: Literal["greeting", "invitation"]
    animation: Animation = "none"
    background: BackgroundPolicy = Field(default_factory=BackgroundPolicy)

    @model_validator(mode="after")
    def validate_choices(self) -> "TemplateContent":
        if len(set(self.themes)) != len(self.themes) or self.default_theme not in self.themes:
            raise ValueError("Invalid theme selection")
        return self


class TemplateCreate(Contract):
    id: Slug
    category_id: Slug
    content: TemplateContent


class TemplateUpdate(Contract):
    revision: int = Field(ge=1)
    content: TemplateContent


class Revision(Contract):
    revision: int = Field(ge=1)


class TemplateView(TemplateCreate):
    revision: int
    published_version: int | None
    latest_version: int


class VersionView(Contract):
    version: int
    content: TemplateContent


class VersionPage(Contract):
    items: list[VersionView]
    total: int


class PublishedTemplate(TemplateCreate):
    version: int


class PublicCatalog(Contract):
    categories: list[CategoryView]
    templates: list[PublishedTemplate]


class AdminCatalog(Contract):
    categories: list[CategoryView]
    templates: list[TemplateView]
