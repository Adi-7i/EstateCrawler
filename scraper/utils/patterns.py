"""
Compiled regex patterns for property data extraction.
Defined once here for performance and reuse across parsers and normalizers.
"""
import re

# ---------------------------------------------------------------------------
# Price patterns
# ---------------------------------------------------------------------------

# Matches: ₹85 Lac, ₹ 1.25 Cr, Rs. 80 Lakh, 80L, 1.5 crore, etc.
PRICE_PATTERN = re.compile(
    r"(?:₹|Rs\.?|INR)?\s*"
    r"([\d,]+(?:\.\d+)?)"
    r"\s*"
    r"(crore|cr|lakh|lac|l|thousand|k)?"
    r"(?:\s+(?:crore|cr|lakh|lac|l|thousand|k))?",
    re.IGNORECASE,
)

PRICE_RAW_PATTERN = re.compile(
    r"(?:₹|Rs\.?|INR)\s*[\d,\.]+\s*(?:crore|cr|lakh|lac|l|k)?",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Area patterns
# ---------------------------------------------------------------------------

AREA_PATTERN = re.compile(
    r"([\d,]+(?:\.\d+)?)\s*(sq\.?\s*(?:ft\.?|feet|meter|metre|m|yd\.?|yard)|sqft|sqm|sft|acres?)",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# BHK / bedroom patterns
# ---------------------------------------------------------------------------

BHK_PATTERN = re.compile(
    r"(\d+)\s*(?:BHK|bhk|bedroom|bed\s*room|BR)",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Bathroom patterns
# ---------------------------------------------------------------------------

BATH_PATTERN = re.compile(
    r"(\d+)\s*(?:bath|bathroom|washroom|toilet)",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Balcony patterns
# ---------------------------------------------------------------------------

BALCONY_PATTERN = re.compile(
    r"(\d+)\s*balcon(?:y|ies)",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Phone number patterns (Indian)
# ---------------------------------------------------------------------------

PHONE_PATTERN = re.compile(
    r"(?:\+91[\-\s]?)?[6789]\d{9}",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# URL quality patterns
# ---------------------------------------------------------------------------

PROPERTY_DETAIL_URL_PATTERNS: list[re.Pattern] = [
    # MagicBricks
    re.compile(r"magicbricks\.com/.*property.*detail", re.IGNORECASE),
    re.compile(r"magicbricks\.com/property-for-sale/.+/[A-Z0-9]{6,}", re.IGNORECASE),
    re.compile(r"magicbricks\.com/flats-.*-in-", re.IGNORECASE),
    re.compile(r"magicbricks\.com/.*-mbid\d+", re.IGNORECASE),
    # 99acres
    re.compile(r"99acres\.com/.*-sale-.*-iid", re.IGNORECASE),
    re.compile(r"99acres\.com/.*detail\.htm", re.IGNORECASE),
    re.compile(r"99acres\.com/.*-\d{6,}\.htm", re.IGNORECASE),
]

LISTING_PAGE_URL_PATTERNS: list[re.Pattern] = [
    re.compile(r"/search[/?]", re.IGNORECASE),
    re.compile(r"/results[/?]", re.IGNORECASE),
    re.compile(r"magicbricks\.com/property-for-sale/residential", re.IGNORECASE),
    re.compile(r"magicbricks\.com/property-for-sale/?[^/]*$", re.IGNORECASE),
    re.compile(r"/buy/?$", re.IGNORECASE),
    re.compile(r"99acres\.com/[a-z-]+-real-estate", re.IGNORECASE),
    re.compile(r"magicbricks\.com/[a-z-]+-in-[a-z-]+/?$", re.IGNORECASE),
]

NOISE_URL_PATTERNS: list[re.Pattern] = [
    re.compile(r"/(blog|article|news|about|contact|faq|career|terms|privacy)", re.IGNORECASE),
    re.compile(r"/login|/signup|/register", re.IGNORECASE),
    re.compile(r"/sitemap", re.IGNORECASE),
    re.compile(r"\.(pdf|docx|xlsx)$", re.IGNORECASE),
]

# ---------------------------------------------------------------------------
# Image filtering noise patterns
# ---------------------------------------------------------------------------

IMAGE_NOISE_PATTERNS = re.compile(
    r"logo|icon|sprite|avatar|placeholder|1x1|pixel|spacer"
    r"|loading|favicon|arrow|button|widget|badge|banner|throbber"
    r"|\.svg$",
    re.IGNORECASE,
)

IMAGE_THUMBNAIL_PATTERNS = re.compile(
    r"[_\-](?:thumb|small|sm|xs|tiny|tn|t|mini)[_\-\.]",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Property-related keywords for scoring
# ---------------------------------------------------------------------------

PROPERTY_KEYWORDS = re.compile(
    r"\b(bhk|sqft|sq\.?ft|apartment|flat|villa|plot|house|price|lac|lakh|cr|crore"
    r"|bedroom|bathroom|balcony|floor|society|builder|locality|possession)\b",
    re.IGNORECASE,
)
