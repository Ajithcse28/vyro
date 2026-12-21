"""External catalog thumbnails keyed by the supplied Amazon India IDs.
Admin-supplied images always take priority. Review usage rights before launch.
"""
AMAZON_PHOTOS = {
    "B000OCFFMW", "B00QRYKY72", "B00LGE1SRS", "B00LGE4DOS", "B07MD4YBR4",
    "B00XJC7HUW", "B01MZGYYCF", "B07TVJ3RQH", "B082WHFCDQ", "B097FZTGXZ",
    "B088GXTJM3", "B0DCZ3WDTB", "B0CKW71QPF", "B0DBGP48NW", "B0FMDL81GS",
}

# Exact ASIN matches on pricehistory.app
OTHER_PHOTOS = {
    # https://pricehistory.app/p/force-2462-socket-combination-set-diy-repair-1mqXNCIm
    "B003AY3Q9A": "https://images.price.tools/images/force-2462-socket-combination-set-diy-l-o3gTCA0i2.jpg",
    # https://pricehistory.app/p/deconstruct-face-gel-sunscreen-spf-50-pa-1KYqFsce
    "B0DZVQY398": "https://images.price.tools/images/deconstruct-face-gel-sunscreen-spf-50-l-r3NdJvdn1.jpg",
    # https://pricehistory.app/p/liberty-warrior-envy-cygnus-safety-shoes-men-AnMp0Byp
    "B0BFRJ51BQ": "https://images.price.tools/images/liberty-warrior-envy-neptune-safety-shoes-l-VUOT9KZh2.jpg",
}


def catalog_photo(asin):
    if asin in AMAZON_PHOTOS:
        return f"https://m.media-amazon.com/images/P/{asin}.01._SCLZZZZZZZ_.jpg"
    return OTHER_PHOTOS.get(asin)
