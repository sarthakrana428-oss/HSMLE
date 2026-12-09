import os
import io
import numpy as np
from PIL import Image, ImageDraw
import pypdf

base_dir = r"C:\PORTAL_PROJECT_2\01_APPLICATION\backend"
img_dir = os.path.join(base_dir, "static", "images", "products")
cat_dir = os.path.join(base_dir, "static", "catalogues")

def create_master_clean_projector():
    # Load original product_23_pro.jpg
    src_path = os.path.join(img_dir, "product_23_pro.jpg")
    im = Image.open(src_path).convert("RGB")
    arr = np.array(im, dtype=np.float32)
    h, w, _ = arr.shape
    
    # Accurate center and radius of the rotary screen
    cx, cy = 484, 370
    r_glass = 132
    col_x_min, col_x_max = 550, 723
    col_y_min, col_y_max = 85, 430

    Y, X = np.ogrid[:h, :w]
    dist = np.sqrt((X - cx)**2 + (Y - cy)**2)
    glass_mask = dist <= r_glass

    # 1. Ground Glass Screen Synthesis
    r_norm = np.clip(dist / r_glass, 0.0, 1.0)
    center_rgb = np.array([214.0, 220.0, 216.0])
    edge_rgb = np.array([184.0, 190.0, 186.0])
    
    glass_surface = np.zeros((h, w, 3), dtype=np.float32)
    for c in range(3):
        glass_surface[:, :, c] = center_rgb[c] - (center_rgb[c] - edge_rgb[c]) * (r_norm ** 1.4)
    
    # Ground glass micro-texture
    np.random.seed(42)
    noise = np.random.normal(0, 1.5, (h, w, 3))
    glass_surface = np.clip(glass_surface + noise, 0, 255)
    
    # Replace entire glass interior
    for c in range(3):
        arr[:, :, c] = np.where(glass_mask, glass_surface[:, :, c], arr[:, :, c])

    # Inpaint white pixels on the surrounding dial bezel (dist between 132 and 165)
    dial_mask = (dist > r_glass) & (dist <= 165)
    white_in_dial = dial_mask & np.all(arr >= 238, axis=-1)
    
    dial_silver = np.array([154.0, 159.0, 158.0])
    for c in range(3):
        arr[:, :, c] = np.where(white_in_dial, dial_silver[c], arr[:, :, c])

    # 2. Inpaint Column Cutouts
    col_mask = (Y >= col_y_min) & (Y <= col_y_max) & (X >= col_x_min) & (X <= col_x_max)
    white_in_col = col_mask & np.all(arr >= 240, axis=-1)
    
    # Inpaint iterative diffusion (35 iterations for smooth metal gradient)
    inpainted = arr.copy()
    for _ in range(35):
        for c in range(3):
            chan = inpainted[:, :, c]
            neighbor_avg = (
                np.roll(chan, 1, axis=0) +
                np.roll(chan, -1, axis=0) +
                np.roll(chan, 1, axis=1) +
                np.roll(chan, -1, axis=1)
            ) / 4.0
            chan[white_in_col] = neighbor_avg[white_in_col]
            inpainted[:, :, c] = chan
            
    # Clean background to the right of column
    for y in range(col_y_min, col_y_max):
        inpainted[y, col_x_max + 1:] = [255.0, 255.0, 255.0]

    arr_out = np.clip(inpainted, 0, 255).astype(np.uint8)

    # 3. Front Handwheel Openings (restore dark bellows behind spokes)
    for y in range(735, 785):
        for x in range(365, 480):
            if np.all(arr_out[y, x] > 230):
                arr_out[y, x] = [32, 34, 36]

    # 4. Base & Feet Geometry Reconstruction
    bot_y = np.zeros(w, dtype=np.int32)
    for x in range(w):
        if x < 297 or x > 749:
            bot_y[x] = 0
        elif x <= 312:
            bot_y[x] = int(1062 + (x - 297) * (4.0 / 15.0))
        elif x <= 342:
            bot_y[x] = 1076
        elif x <= 575:
            bot_y[x] = int(1066 + (x - 342) * (32.0 / 233.0))
        elif x <= 615:
            bot_y[x] = 1108
        else:
            bot_y[x] = int(1098 - (x - 615) * (93.0 / 134.0))

    # Inpaint any white cutout noise inside base metal
    for x in range(297, 750):
        y_lim = bot_y[x]
        for y in range(max(950, y_lim - 60), y_lim):
            if np.mean(arr_out[y, x]) > 230:
                if x <= 312:
                    arr_out[y, x] = [108, 112, 114]
                elif (x >= 312 and x <= 342 and y >= 1063):
                    arr_out[y, x] = [24, 26, 27]
                elif (x >= 575 and x <= 615 and y >= 1095):
                    arr_out[y, x] = [22, 24, 25]
                elif x <= 575:
                    arr_out[y, x] = [84, 89, 91]
                else:
                    arr_out[y, x] = [92, 96, 98]

    # Solid rubber feet
    for x in range(312, 343):
        for y in range(1065, 1077):
            arr_out[y, x] = [24, 26, 28]

    for x in range(575, 616):
        for y in range(1096, 1109):
            arr_out[y, x] = [22, 24, 26]

    # Subtle dark bottom lip groove along front face
    for x in range(343, 575):
        y_b = bot_y[x]
        arr_out[y_b - 2:y_b, x] = [32, 35, 36]

    # Wipe out all dirty legacy sawteeth/cutout noise below machine to pure white
    for x in range(w):
        y_lim = bot_y[x]
        if y_lim > 0:
            arr_out[y_lim:, x] = [255, 255, 255]

    # 5. Synthesize Professional Studio Contact Shadow
    shadow_canvas = Image.new("L", (w, h), 0)
    s_draw = ImageDraw.Draw(shadow_canvas)
    s_draw.ellipse([305, 1072, 350, 1084], fill=160)
    s_draw.ellipse([568, 1102, 622, 1118], fill=175)
    s_draw.polygon([
        (310, 1075), (575, 1107), (640, 1100), (620, 1120), (330, 1088)
    ], fill=90)

    from PIL import ImageFilter
    blurred_shadow = shadow_canvas.filter(ImageFilter.GaussianBlur(radius=4.5))
    s_arr = np.array(blurred_shadow, dtype=np.float32) / 255.0

    # Vectorized smooth shadow application
    bot_y_arr = bot_y[np.newaxis, :]
    y_coords = np.arange(h)[:, np.newaxis]
    shadow_mask = (y_coords >= bot_y_arr - 1) & (bot_y_arr > 0)
    factor = 1.0 - s_arr * 0.45

    arr_final = arr_out.astype(np.float32)
    for c in range(3):
        arr_final[:, :, c] = np.where(shadow_mask, np.clip(arr_final[:, :, c] * factor, 0, 255), arr_final[:, :, c])

    # Convert to PIL for sharp reticle rendering
    res_img = Image.fromarray(arr_final.astype(np.uint8))
    draw = ImageDraw.Draw(res_img)

    # Reticle outer border ring
    draw.ellipse([cx - r_glass, cy - r_glass, cx + r_glass, cy + r_glass], outline=(50, 55, 55), width=1)
    
    # Reticle Crosshairs: fine dark charcoal lines (width 1)
    reticle_color = (28, 30, 30)
    draw.line([(cx - r_glass + 3, cy), (cx + r_glass - 3, cy)], fill=reticle_color, width=1)
    draw.line([(cx, cy - r_glass + 3), (cx, cy + r_glass - 3)], fill=reticle_color, width=1)
    
    # Center alignment ticks (±6 px)
    draw.line([(cx - 1, cy - 6), (cx - 1, cy + 6)], fill=(45, 50, 50), width=1)
    draw.line([(cx + 1, cy - 6), (cx + 1, cy + 6)], fill=(45, 50, 50), width=1)
    draw.line([(cx - 6, cy - 1), (cx + 6, cy - 1)], fill=(45, 50, 50), width=1)
    draw.line([(cx - 6, cy + 1), (cx + 6, cy + 1)], fill=(45, 50, 50), width=1)

    return res_img

def make_square_image(img, target_size=(1000, 1000)):
    # Create white canvas
    canvas = Image.new("RGB", target_size, (255, 255, 255))
    w, h = img.size
    # Fit into target_size with padding
    pad = 40
    max_w = target_size[0] - 2 * pad
    max_h = target_size[1] - 2 * pad
    ratio = min(max_w / w, max_h / h)
    new_w = int(w * ratio)
    new_h = int(h * ratio)
    resized = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
    offset_x = (target_size[0] - new_w) // 2
    offset_y = (target_size[1] - new_h) // 2
    canvas.paste(resized, (offset_x, offset_y))
    return canvas

def update_catalogue_pdf(pdf_path, new_img):
    if not os.path.exists(pdf_path):
        print(f"Catalogue not found: {pdf_path}")
        return
    reader = pypdf.PdfReader(pdf_path)
    writer = pypdf.PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    
    # Replace the machine image on page 0
    page0 = writer.pages[0]
    replaced = False
    for img in page0.images:
        # X8.jpg or large image
        if "8" in img.name or len(img.data) > 20000:
            print(f"  Replacing {img.name} in {os.path.basename(pdf_path)}")
            img.replace(new_img)
            replaced = True
            break
            
    if replaced:
        tmp_path = pdf_path + ".tmp"
        with open(tmp_path, "wb") as f:
            writer.write(f)
        os.replace(tmp_path, pdf_path)
        print(f"  [SUCCESS] Updated {os.path.basename(pdf_path)}")
    else:
        print(f"  [WARN] No matching image found in {os.path.basename(pdf_path)}")

print("=== Starting HSMLE Image & Catalogue Restoration ===")
clean_pro = create_master_clean_projector()

# 1. Save product_23_pro.jpg
p23_pro_path = os.path.join(img_dir, "product_23_pro.jpg")
clean_pro.save(p23_pro_path, quality=95)
print(f"[OK] Saved {p23_pro_path} (size={clean_pro.size})")

# 2. Save product_23.jpg and product_24.jpg (1000x1000 square)
clean_sq = make_square_image(clean_pro, (1000, 1000))
p23_path = os.path.join(img_dir, "product_23.jpg")
p24_path = os.path.join(img_dir, "product_24.jpg")
clean_sq.save(p23_path, quality=95)
clean_sq.save(p24_path, quality=95)
print(f"[OK] Saved {p23_path} (size={clean_sq.size})")
print(f"[OK] Saved {p24_path} (size={clean_sq.size})")

# 3. Update Catalogues
cat_vpp200 = os.path.join(cat_dir, "BENCHTOP-VERTICAL-PROFILE-PROJECTOR-VPP-200.pdf")
cat_vpp300 = os.path.join(cat_dir, "BENCHTOP-VERTICAL-PROFILE-PROJECTOR-VPP-300.pdf")

update_catalogue_pdf(cat_vpp200, clean_pro)
update_catalogue_pdf(cat_vpp300, clean_sq)

# 4. Sync SQLite catalogue metadata
import sqlite3
import hashlib
db_path = os.path.join(base_dir, "data", "hsmle.db")
conn = sqlite3.connect(db_path)
cur = conn.cursor()
for slug, path in [("benchtop-vertical-profile-projector-vpp-200", cat_vpp200), ("benchtop-vertical-profile-projector-vpp-300", cat_vpp300)]:
    if os.path.exists(path):
        size = os.path.getsize(path)
        with open(path, "rb") as f:
            sha = hashlib.sha256(f.read()).hexdigest()
        cur.execute("UPDATE products SET catalogue_size_bytes = ?, catalogue_sha256 = ? WHERE slug = ?", (size, sha, slug))
        print(f"[DB] Updated {slug}: size={size}, sha={sha[:12]}...")
conn.commit()
conn.close()

print("=== All Restorations Complete ===")
