"""
Country code mappings for Eurostat (2-letter to 3-letter ISO)
"""

EUROSTAT_TO_ISO = {
    # European Union
    'AT': 'AUT',  # Austria
    'BE': 'BEL',  # Belgium
    'BG': 'BGR',  # Bulgaria
    'CY': 'CYP',  # Cyprus
    'CZ': 'CZE',  # Czech Republic
    'DE': 'DEU',  # Germany
    'DK': 'DNK',  # Denmark
    'EE': 'EST',  # Estonia
    'EL': 'GRC',  # Greece (Eurostat uses EL)
    'ES': 'ESP',  # Spain
    'FI': 'FIN',  # Finland
    'FR': 'FRA',  # France
    'HR': 'HRV',  # Croatia
    'HU': 'HUN',  # Hungary
    'IE': 'IRL',  # Ireland
    'IT': 'ITA',  # Italy
    'LT': 'LTU',  # Lithuania
    'LU': 'LUX',  # Luxembourg
    'LV': 'LVA',  # Latvia
    'MT': 'MLT',  # Malta
    'NL': 'NLD',  # Netherlands
    'PL': 'POL',  # Poland
    'PT': 'PRT',  # Portugal
    'RO': 'ROU',  # Romania
    'SE': 'SWE',  # Sweden
    'SI': 'SVN',  # Slovenia
    'SK': 'SVK',  # Slovakia

    # Other European countries
    'UK': 'GBR',  # United Kingdom
    'NO': 'NOR',  # Norway
    'CH': 'CHE',  # Switzerland
    'TR': 'TUR',  # Turkey
    'ME': 'MNE',  # Montenegro
    'MK': 'MKD',  # North Macedonia
    'RS': 'SRB',  # Serbia
    'AL': 'ALB',  # Albania
    'BA': 'BIH',  # Bosnia and Herzegovina
    'XK': 'XKX',  # Kosovo (not ISO, but Eurostat uses it)

    # Special aggregates (not countries, but appear in Eurostat)
    'EU27_2020': None,  # European Union (27)
    'EU28': None,  # European Union (28) - historical
    'EA19': None,  # Euro area (19)
    'EA20': None,  # Euro area (20)
}

# Reverse mapping
ISO_TO_EUROSTAT = {v: k for k, v in EUROSTAT_TO_ISO.items() if v}

# Country names in English
COUNTRY_NAMES = {
    'AUT': 'Austria',
    'BEL': 'Belgium',
    'BGR': 'Bulgaria',
    'CYP': 'Cyprus',
    'CZE': 'Czech Republic',
    'DEU': 'Germany',
    'DNK': 'Denmark',
    'EST': 'Estonia',
    'GRC': 'Greece',
    'ESP': 'Spain',
    'FIN': 'Finland',
    'FRA': 'France',
    'HRV': 'Croatia',
    'HUN': 'Hungary',
    'IRL': 'Ireland',
    'ITA': 'Italy',
    'LTU': 'Lithuania',
    'LUX': 'Luxembourg',
    'LVA': 'Latvia',
    'MLT': 'Malta',
    'NLD': 'Netherlands',
    'POL': 'Poland',
    'PRT': 'Portugal',
    'ROU': 'Romania',
    'SWE': 'Sweden',
    'SVN': 'Slovenia',
    'SVK': 'Slovakia',
    'GBR': 'United Kingdom',
    'NOR': 'Norway',
    'CHE': 'Switzerland',
    'TUR': 'Turkey',
}


def eurostat_to_iso(eurostat_code: str) -> str:
    """Convert Eurostat 2-letter code to ISO 3-letter code"""
    return EUROSTAT_TO_ISO.get(eurostat_code, eurostat_code)


def iso_to_eurostat(iso_code: str) -> str:
    """Convert ISO 3-letter code to Eurostat 2-letter code"""
    return ISO_TO_EUROSTAT.get(iso_code, iso_code)


def get_country_name(iso_code: str) -> str:
    """Get country name from ISO code"""
    return COUNTRY_NAMES.get(iso_code, iso_code)


def is_eu_country(iso_code: str) -> bool:
    """Check if country is in European Union"""
    eu_countries = [
        'AUT', 'BEL', 'BGR', 'HRV', 'CYP', 'CZE', 'DNK', 'EST',
        'FIN', 'FRA', 'DEU', 'GRC', 'HUN', 'IRL', 'ITA', 'LVA',
        'LTU', 'LUX', 'MLT', 'NLD', 'POL', 'PRT', 'ROU', 'SVK',
        'SVN', 'ESP', 'SWE'
    ]
    return iso_code in eu_countries