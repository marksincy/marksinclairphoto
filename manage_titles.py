import os
import re
import json

TITLES_FILE = "photo_titles.json"
VALID_EXTS = ('.html',)

def extract_cards(html_content):
    card_pattern = r'(<article[^>]*class="[^"]*photo-card[^"]*"[^>]*>[\s\S]*?<\/article>)'
    return list(re.finditer(card_pattern, html_content))

def scan_site():
    catalog = {}
    if os.path.exists(TITLES_FILE):
        try:
            with open(TITLES_FILE, "r", encoding="utf-8") as f:
                catalog = json.load(f)
        except Exception:
            catalog = {}

    found_count = 0
    for root, _, files in os.walk("galleries"):
        for f in files:
            if f.endswith(".html"):
                path = os.path.join(root, f)
                with open(path, "r", encoding="utf-8") as file:
                    html = file.read()
                
                cards = extract_cards(html)
                if not cards:
                    continue
                
                if path not in catalog:
                    catalog[path] = []

                existing_map = {item.get("src", "").split("?")[0]: item for item in catalog[path]}
                updated_list = []

                for match in cards:
                    block = match.group(0)
                    img_m = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', block)
                    src = img_m.group(1) if img_m else ""
                    clean_src = src.split("?")[0]
                    
                    title_m = re.search(r'<h3[^>]*>(.*?)<\/h3>', block)
                    current_title = title_m.group(1).strip() if title_m else ""

                    sub_m = re.search(r'<p[^>]*>(.*?)<\/p>', block)
                    current_sub = sub_m.group(1).strip() if sub_m else ""

                    if clean_src in existing_map:
                        item = existing_map[clean_src]
                        if not item.get("title"):
                            item["title"] = current_title
                        if not item.get("subtitle"):
                            item["subtitle"] = current_sub
                        updated_list.append(item)
                    else:
                        updated_list.append({
                            "src": src,
                            "filename": os.path.basename(src),
                            "title": current_title if current_title else "Untitled",
                            "subtitle": current_sub
                        })
                    found_count += 1

                catalog[path] = updated_list

    with open(TITLES_FILE, "w", encoding="utf-8") as f:
        json.dump(catalog, f, indent=2, ensure_ascii=False)
    
    print(f"✓ Scanned galleries and indexed {found_count} images into '{TITLES_FILE}'.")

def apply_titles():
    if not os.path.exists(TITLES_FILE):
        print(f"! '{TITLES_FILE}' not found. Run scan first.")
        return

    with open(TITLES_FILE, "r", encoding="utf-8") as f:
        catalog = json.load(f)

    updated_files = 0
    for path, items in catalog.items():
        if not os.path.exists(path):
            continue

        with open(path, "r", encoding="utf-8") as f:
            html = f.read()

        cards = extract_cards(html)
        if not cards:
            continue

        # Map by image filename
        title_lookup = {item.get("src", "").split("?")[0]: item for item in items}
        title_lookup_by_fn = {os.path.basename(item.get("src", "").split("?")[0]): item for item in items}

        def replace_card(match):
            block = match.group(0)
            img_m = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', block)
            if not img_m:
                return block
            
            src = img_m.group(1)
            clean_src = src.split("?")[0]
            fn = os.path.basename(clean_src)

            entry = title_lookup.get(clean_src) or title_lookup_by_fn.get(fn)
            if not entry:
                return block

            new_title = entry.get("title", "").strip()
            new_sub = entry.get("subtitle", "").strip()

            if new_title:
                block = re.sub(r'(<h3[^>]*>).*?(<\/h3>)', rf'\g<1>{new_title}\g<2>', block)
                block = re.sub(r'(alt=["\'])[^"\']*(["\'])', rf'\g<1>{new_title}\g<2>', block)
            if new_sub:
                if "<p" in block:
                    block = re.sub(r'(<p[^>]*>).*?(<\/p>)', rf'\g<1>{new_sub}\g<2>', block)
                else:
                    block = re.sub(r'(<\/h3>)', rf'\g<1>\n            <p>{new_sub}</p>', block)

            # Update onclick openLightbox call if present
            block = re.sub(
                r'(openLightbox\([^,]+,\s*[\'"])[^\'"]*([\'"],\s*[\'"])[^\'"]*([\'"]\))',
                rf'\g<1>{new_title}\g<2>{new_sub}\g<3>',
                block
            )
            return block

        card_pattern = r'(<article[^>]*class="[^"]*photo-card[^"]*"[^>]*>[\s\S]*?<\/article>)'
        new_html = re.sub(card_pattern, replace_card, html)

        if new_html != html:
            with open(path, "w", encoding="utf-8") as f:
                f.write(new_html)
            updated_files += 1
            print(f"✓ Updated titles in {path}")

    print(f"\nDone! Applied custom titles across {updated_files} gallery files.")

if __name__ == "__main__":
    import sys
    if "--apply" in sys.argv:
        apply_titles()
    else:
        scan_site()
