"""Pure smart column auto-mapper supporting English and Arabic business headers."""

import re
from collections.abc import Sequence

REQUIRED_FIELDS: tuple[str, ...] = ("product", "quantity", "unit_price")
OPTIONAL_FIELDS: tuple[str, ...] = (
    "unit_cost",
    "order_date",
    "region",
    "payment_method",
    "order_id",
)
CANONICAL_FIELDS: tuple[str, ...] = REQUIRED_FIELDS + OPTIONAL_FIELDS

FIELD_LABELS: dict[str, str] = {
    "product": "Product",
    "quantity": "Quantity",
    "unit_price": "Unit Price",
    "unit_cost": "Unit Cost",
    "order_date": "Order Date",
    "region": "Region",
    "payment_method": "Payment Method",
    "order_id": "Order ID",
}

_ARABIC_DIACRITICS_RE = re.compile(r"[\u064b-\u065f\u0670\u0640]")
_SEPARATOR_RE = re.compile(r"[_\-/\\.,;:()\[\]{}]+")
_WHITESPACE_RE = re.compile(r"\s+")

_ARABIC_CHAR_TRANS = str.maketrans({
    "\u0623": "\u0627",  # Alef with hamza above -> bare Alef
    "\u0625": "\u0627",  # Alef with hamza below -> bare Alef
    "\u0622": "\u0627",  # Alef with madda -> bare Alef
    "\u0671": "\u0627",  # Alef wasla -> bare Alef
    "\u0629": "\u0647",  # Teh marbuta -> Heh
    "\u0649": "\u064a",  # Alef maksura -> Yeh
})

# Exact normalized aliases per canonical field (normalized via _normalize_header).
_RAW_EXACT_ALIASES: dict[str, tuple[str, ...]] = {
    "product": (
        "product",
        "product name",
        "product title",
        "item",
        "item name",
        "item description",
        "sku",
        "sku name",
        "goods",
        "merchandise",
        "المنتج",
        "اسم المنتج",
        "منتج",
        "الصنف",
        "اسم الصنف",
        "صنف",
        "السلعة",
        "اسم السلعة",
        "البند",
    ),
    "quantity": (
        "quantity",
        "qty",
        "units",
        "units sold",
        "quantity sold",
        "item qty",
        "order qty",
        "order quantity",
        "count",
        "الكمية",
        "كمية",
        "الكمية المباعة",
        "العدد",
        "عدد",
        "عدد الوحدات",
    ),
    "unit_price": (
        "unit price",
        "price",
        "selling price",
        "sale price",
        "item price",
        "price per unit",
        "unit rate",
        "rate",
        "السعر",
        "سعر",
        "سعر الوحدة",
        "سعر البيع",
        "سعر القطعة",
        "سعر الصنف",
        "ثمن الوحدة",
    ),
    "unit_cost": (
        "unit cost",
        "cost",
        "cost price",
        "cost per unit",
        "item cost",
        "purchase cost",
        "buying cost",
        "purchase price",
        "التكلفة",
        "تكلفة",
        "سعر التكلفة",
        "تكلفة الوحدة",
        "سعر الشراء",
        "تكلفة الصنف",
    ),
    "order_date": (
        "order date",
        "date",
        "sale date",
        "sales date",
        "transaction date",
        "invoice date",
        "purchase date",
        "created at",
        "التاريخ",
        "تاريخ",
        "تاريخ الطلب",
        "تاريخ الفاتورة",
        "تاريخ البيع",
        "تاريخ العملية",
    ),
    "region": (
        "region",
        "city",
        "area",
        "state",
        "province",
        "governorate",
        "branch",
        "location",
        "territory",
        "zone",
        "المنطقة",
        "منطقة",
        "المحافظة",
        "محافظة",
        "المدينة",
        "مدينة",
        "الفرع",
        "فرع",
        "الاقليم",
        "الموقع",
    ),
    "payment_method": (
        "payment method",
        "payment",
        "payment type",
        "payment mode",
        "payment channel",
        "pay method",
        "tender",
        "طريقة الدفع",
        "وسيلة الدفع",
        "نوع الدفع",
        "الية الدفع",
        "الدفع",
    ),
    "order_id": (
        "order id",
        "order no",
        "order number",
        "order num",
        "order code",
        "invoice",
        "invoice id",
        "invoice no",
        "invoice number",
        "transaction id",
        "receipt no",
        "receipt id",
        "id",
        "رقم الطلب",
        "كود الطلب",
        "معرف الطلب",
        "رقم الفاتورة",
        "كود الفاتورة",
        "رقم العملية",
        "رقم الايصال",
    ),
}

# Tokens that indicate aggregate totals rather than per-unit prices/costs.
_AGGREGATE_GUARD_TOKENS: frozenset[str] = frozenset({
    "total",
    "revenue",
    "profit",
    "margin",
    "net",
    "gross",
    "subtotal",
    "اجمالي",
    "مجموع",
    "الايراد",
    "ايراد",
    "ربح",
    "هامش",
    "صافي",
})

_SUBSTRING_KEYWORDS: dict[str, tuple[str, ...]] = {
    "product": ("product", "المنتج", "الصنف", "سلعه"),
    "quantity": ("quantity", "qty", "الكميه", "العدد"),
    "unit_price": ("unit price", "selling price", "سعر الوحده", "سعر البيع", "السعر"),
    "unit_cost": ("unit cost", "سعر التكلفه", "تكلفه الوحده", "التكلفه"),
    "order_date": ("date", "تاريخ"),
    "region": ("region", "governorate", "المنطقه", "المحافظه", "المدينه"),
    "payment_method": ("payment", "طريقه الدفع", "وسيله الدفع"),
    "order_id": ("order id", "invoice", "رقم الطلب", "رقم الفاتوره"),
}


def _normalize_header(raw: str) -> str:
    """Normalize English/Arabic column names into a comparable token string."""
    text = str(raw).strip().lower()
    text = _ARABIC_DIACRITICS_RE.sub("", text)
    text = text.translate(_ARABIC_CHAR_TRANS)
    text = _SEPARATOR_RE.sub(" ", text)
    return _WHITESPACE_RE.sub(" ", text).strip()


_NORMALIZED_ALIASES: dict[str, frozenset[str]] = {
    field: frozenset(_normalize_header(alias) for alias in aliases)
    for field, aliases in _RAW_EXACT_ALIASES.items()
}


def _score_candidate(norm_col: str, raw_col: str, canonical: str) -> int:
    """Score how strongly a normalized user header matches a canonical field."""
    if not norm_col:
        return 0

    if raw_col.strip().lower() == canonical:
        return 100

    tokens = set(norm_col.split())
    if canonical in {"unit_price", "unit_cost"} and (tokens & _AGGREGATE_GUARD_TOKENS):
        return 0

    if norm_col in _NORMALIZED_ALIASES[canonical]:
        return 90

    for phrase in _SUBSTRING_KEYWORDS[canonical]:
        if phrase in norm_col:
            # Prevent 'cost' headers from matching 'price' or vice versa.
            if canonical == "unit_price" and ("cost" in tokens or "تكلفه" in norm_col):
                continue
            if canonical == "unit_cost" and ("بيع" in norm_col):
                continue
            return 70

    return 0


def suggest_column_mapping(columns: Sequence[str]) -> dict[str, str]:
    """
    Map user dataset headers to canonical Business Data Analyzer fields.

    Returns a dictionary ``{user_column: canonical_field}`` compatible directly
    with ``AnalysisConfig.column_map`` and UI dropdown pre-population.
    Each user column and each canonical field is assigned at most once.
    """
    scored_pairs: list[tuple[int, int, int, str, str]] = []

    for col_idx, col_name in enumerate(columns):
        col_str = str(col_name)
        norm_col = _normalize_header(col_str)
        for field_priority, canonical in enumerate(CANONICAL_FIELDS):
            score = _score_candidate(norm_col, col_str, canonical)
            if score > 0:
                scored_pairs.append(
                    (score, -field_priority, -col_idx, col_str, canonical)
                )

    scored_pairs.sort(reverse=True)

    used_columns: set[str] = set()
    used_canonicals: set[str] = set()
    mapping: dict[str, str] = {}

    for _, _, _, col_str, canonical in scored_pairs:
        if col_str in used_columns or canonical in used_canonicals:
            continue
        mapping[col_str] = canonical
        used_columns.add(col_str)
        used_canonicals.add(canonical)

    return mapping


def build_pipeline_column_map(
    canonical_selections: dict[str, str | None],
    source_columns: Sequence[str],
) -> dict[str, str]:
    """
    Convert UI canonical dropdown selections ``{canonical: source_col | None}``
    into a safe ``df.rename(columns=...)`` dictionary ``{source_col: canonical}``.

    Also sidelines any unmapped source column whose original name collides with a
    mapped canonical target so ``df.rename`` never produces duplicate columns.
    """
    rename_map: dict[str, str] = {}
    mapped_targets: set[str] = set()

    for canonical, source_col in canonical_selections.items():
        if source_col:
            rename_map[source_col] = canonical
            mapped_targets.add(canonical)

    existing_names = {str(c) for c in source_columns}
    for col in source_columns:
        col_str = str(col)
        if col_str not in rename_map and col_str in mapped_targets:
            sidelined = f"_unmapped_{col_str}"
            counter = 2
            while sidelined in existing_names or sidelined in rename_map.values():
                sidelined = f"_unmapped_{col_str}_{counter}"
                counter += 1
            rename_map[col_str] = sidelined

    return rename_map
