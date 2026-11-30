import os
import math
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

BASE_DIR = str(Path(__file__).resolve().parent)
AUDIO_DIR = os.path.join(BASE_DIR, "audio")
FRAMES_DIR = os.path.join(BASE_DIR, "frames")
CLIPS_DIR = os.path.join(BASE_DIR, "clips")
FINAL_VIDEO = os.path.join(BASE_DIR, "SAFE_CAP_PLUS_CIIA6_PRODUCT_TRAILER.mp4")

os.makedirs(FRAMES_DIR, exist_ok=True)
os.makedirs(CLIPS_DIR, exist_ok=True)

WIDTH = 1920
HEIGHT = 1080
FPS = 24

FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REGULAR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"

def get_font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except:
        return ImageFont.load_default()

font_hero = get_font(FONT_BOLD, 68)
font_title = get_font(FONT_BOLD, 50)
font_subtitle = get_font(FONT_REGULAR, 28)
font_body = get_font(FONT_REGULAR, 22)
font_badge = get_font(FONT_BOLD, 20)
font_mono = get_font(FONT_MONO, 24)
font_stat_num = get_font(FONT_BOLD, 62)

ASSETS_DIR = str(Path(BASE_DIR).parent / "frontend" / "public" / "assets")
SCREENS_DIR = os.path.join(ASSETS_DIR, "screens")

img_dashboard = Image.open(os.path.join(SCREENS_DIR, "dashboard.png")).convert("RGBA") if os.path.exists(os.path.join(SCREENS_DIR, "dashboard.png")) else None
img_safety = Image.open(os.path.join(SCREENS_DIR, "safety.png")).convert("RGBA") if os.path.exists(os.path.join(SCREENS_DIR, "safety.png")) else None
img_caregiver = Image.open(os.path.join(SCREENS_DIR, "caregiver.png")).convert("RGBA") if os.path.exists(os.path.join(SCREENS_DIR, "caregiver.png")) else None

def get_duration(audio_file):
    res = subprocess.run(
        ['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'default=noprint_wrappers=1:nokey=1', audio_file],
        stdout=subprocess.PIPE
    ).stdout.decode().strip()
    return float(res)

def draw_top_nav(draw):
    draw.rounded_rectangle([(80, 35), (WIDTH - 80, 95)], radius=16, fill=(18, 25, 42), outline=(40, 52, 80), width=1)
    # Brand icon
    draw.ellipse([(105, 50), (135, 80)], fill=(16, 185, 129))
    draw.text((150, 50), "SAFE CAP⁺", fill=(255, 255, 255), font=get_font(FONT_BOLD, 24))
    draw.text((310, 53), "|  Neuro-Symbolic Medication Safety", fill=(148, 163, 184), font=get_font(FONT_REGULAR, 20))
    # Badge
    badge_x = WIDTH - 510
    draw.rounded_rectangle([(badge_x, 46), (WIDTH - 105, 84)], radius=18, fill=(26, 36, 58), outline=(56, 189, 248), width=1)
    draw.text((badge_x + 18, 52), "🏛️ CIIA-6 National Innovation Exhibition", fill=(56, 189, 248), font=font_badge)

def paste_mockup(base_img, screen_img, box, title_bar="Live System Interface"):
    # box = (x, y, w, h)
    bx, by, bw, bh = box
    draw = ImageDraw.Draw(base_img)
    # Window Chrome
    draw.rounded_rectangle([(bx, by), (bx + bw, by + bh)], radius=16, fill=(15, 23, 42), outline=(51, 65, 85), width=2)
    # Title bar
    draw.rounded_rectangle([(bx, by), (bx + bw, by + 40)], radius=16, fill=(30, 41, 59))
    draw.rectangle([(bx, by + 25), (bx + bw, by + 40)], fill=(30, 41, 59))
    # Mac buttons
    draw.ellipse([(bx + 15, by + 14), (bx + 27, by + 26)], fill=(239, 68, 68))
    draw.ellipse([(bx + 35, by + 14), (bx + 47, by + 26)], fill=(234, 179, 8))
    draw.ellipse([(bx + 55, by + 14), (bx + 67, by + 26)], fill=(34, 197, 94))
    draw.text((bx + 85, by + 10), title_bar, fill=(148, 163, 184), font=get_font(FONT_REGULAR, 16))
    
    # Inner screenshot scaled
    if screen_img:
        inner_w = bw - 4
        inner_h = bh - 42
        scaled = screen_img.resize((inner_w, inner_h), Image.Resampling.LANCZOS)
        base_img.paste(scaled, (bx + 2, by + 41), scaled)

def render_scene(scene_id, duration_sec, render_func, audio_path):
    scene_frames_dir = os.path.join(FRAMES_DIR, scene_id)
    os.makedirs(scene_frames_dir, exist_ok=True)
    num_frames = int(duration_sec * FPS)
    print(f"Rendering {scene_id}: {num_frames} frames ({duration_sec:.2f}s)...")
    
    for f in range(num_frames):
        frame_path = os.path.join(scene_frames_dir, f"frame_{f:04d}.png")
        if not os.path.exists(frame_path):
            img = render_func(f, num_frames)
            img.save(frame_path)
            
    print(f"Finished rendering frames for {scene_id}!")
    
    # Compile clip with ffmpeg
    clip_path = os.path.join(CLIPS_DIR, f"{scene_id}.mp4")
    
    cmd = [
        "ffmpeg", "-y",
        "-framerate", str(FPS),
        "-i", os.path.join(scene_frames_dir, "frame_%04d.png"),
        "-i", audio_path,
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-shortest",
        clip_path
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"Compiled clip: {clip_path}")
    return clip_path

# ==================== SCENE RENDER FUNCTIONS ====================

def scene1_renderer(f, total):
    t = f / total
    img = Image.new("RGBA", (WIDTH, HEIGHT), (11, 15, 25))
    draw = ImageDraw.Draw(img)
    draw_top_nav(draw)
    
    # Badge
    draw.rounded_rectangle([(80, 130), (390, 175)], radius=12, fill=(239, 68, 68, 40), outline=(239, 68, 68), width=1)
    draw.text((98, 142), "THE GERIATRIC CRISIS", fill=(248, 113, 113), font=font_badge)
    
    draw.text((80, 205), "Millions of Elderly Patients.", fill=(255, 255, 255), font=font_hero)
    draw.text((80, 290), "Zero Active Drug Protection.", fill=(239, 68, 68), font=font_hero)
    draw.text((80, 395), "Standard medicine containers are passive plastic vials that cannot warn patients.", fill=(203, 213, 225), font=font_subtitle)
    draw.text((80, 440), "Ordinary alarm apps remind users to take pills—even if that combination is fatal.", fill=(148, 163, 184), font=font_subtitle)
    
    cards = [
        {"val": "5 to 8+", "lbl": "Daily Prescriptions per Senior", "col": (248, 113, 113)},
        {"val": "₹18,000 Cr", "lbl": "Annual Indian Adverse Drug Cost", "col": (251, 146, 60)},
        {"val": "1.3 Million", "lbl": "Preventable Hospitalizations", "col": (239, 68, 68)}
    ]
    for i, c in enumerate(cards):
        cx = 80 + i * 590
        cy = 550
        draw.rounded_rectangle([(cx, cy), (cx + 560, cy + 260)], radius=20, fill=(20, 27, 45), outline=(51, 65, 85), width=2)
        draw.text((cx + 40, cy + 40), c["val"], fill=c["col"], font=font_stat_num)
        draw.text((cx + 40, cy + 130), c["lbl"], fill=(226, 232, 240), font=font_subtitle)
        draw.rounded_rectangle([(cx + 40, cy + 200), (cx + 260, cy + 204)], radius=2, fill=c["col"])
    return img

def scene2_renderer(f, total):
    t = f / total
    img = Image.new("RGBA", (WIDTH, HEIGHT), (11, 15, 25))
    draw = ImageDraw.Draw(img)
    draw_top_nav(draw)
    
    draw.rounded_rectangle([(80, 130), (430, 175)], radius=12, fill=(16, 185, 129, 40), outline=(16, 185, 129), width=1)
    draw.text((98, 142), "THE HARDWARE INNOVATION", fill=(52, 211, 153), font=font_badge)
    
    draw.text((80, 205), "SAFE CAP⁺ Smart Packaging", fill=(255, 255, 255), font=font_hero)
    draw.text((80, 290), "Sub-₹0.50 Cyber-Physical Retrofit", fill=(52, 211, 153), font=font_hero)
    
    # Left specs, Right feature card
    draw.text((80, 400), "• Push-and-turn child-resistant cap protects multi-generational homes.", fill=(226, 232, 240), font=font_subtitle)
    draw.text((80, 460), "• Standard 4.00\" × 2.30\" thermal prescription label retrofit.", fill=(226, 232, 240), font=font_subtitle)
    draw.text((80, 520), "• Sub-50 paisa unit economics vs. ₹2,500+ for electronic IoT caps.", fill=(52, 211, 153), font=font_subtitle)
    draw.text((80, 580), "• Zero batteries. Zero charging. 100% industrial scale readiness.", fill=(226, 232, 240), font=font_subtitle)
    
    # Right Blueprint Box
    bx, by, bw, bh = 1100, 370, 740, 540
    draw.rounded_rectangle([(bx, by), (bx + bw, by + bh)], radius=20, fill=(18, 25, 42), outline=(52, 211, 153), width=2)
    draw.text((bx + 40, by + 40), "PHYSICAL PACKAGING SPEC", fill=(52, 211, 153), font=get_font(FONT_BOLD, 26))
    draw.text((bx + 40, by + 100), "Label Size: 4.00\" × 2.30\" High-Density Thermal", fill=(203, 213, 225), font=font_body)
    draw.text((bx + 40, by + 145), "Cap Spec: 38mm / 45mm Child-Resistant Locking", fill=(203, 213, 225), font=font_body)
    draw.text((bx + 40, by + 190), "QR Payload: Encrypted Patient, Rx & Med Schedule", fill=(203, 213, 225), font=font_body)
    draw.text((bx + 40, by + 235), "Signature: HMAC-SHA256 Cryptographic Authentication", fill=(56, 189, 248), font=font_body)
    draw.text((bx + 40, by + 280), "Regulatory: Aligned with FDA 21 CFR Part 11 & CDSCO", fill=(203, 213, 225), font=font_body)
    
    # Badge at bottom of card
    draw.rounded_rectangle([(bx + 40, by + 370), (bx + bw - 40, by + 480)], radius=14, fill=(16, 185, 129, 30), outline=(16, 185, 129), width=1)
    draw.text((bx + 60, by + 400), "COST REDUCTION FACTOR: > 99%", fill=(52, 211, 153), font=get_font(FONT_BOLD, 24))
    draw.text((bx + 60, by + 438), "Standard Pharmacy Printing vs Expensive BLE Chips", fill=(203, 213, 225), font=get_font(FONT_REGULAR, 18))
    
    return img

def scene3_renderer(f, total):
    t = f / total
    img = Image.new("RGBA", (WIDTH, HEIGHT), (11, 15, 25))
    draw = ImageDraw.Draw(img)
    draw_top_nav(draw)
    
    draw.rounded_rectangle([(80, 130), (430, 175)], radius=12, fill=(56, 189, 248, 40), outline=(56, 189, 248), width=1)
    draw.text((98, 142), "PATIENT EXPERIENCE", fill=(56, 189, 248), font=font_badge)
    
    draw.text((80, 205), "Zero-Jargon Smart Ingestion", fill=(255, 255, 255), font=font_hero)
    draw.text((80, 290), "Scan Cap. Verify Dose in 1 Click.", fill=(56, 189, 248), font=font_hero)
    
    # Left explanation
    draw.text((80, 400), "No login friction. No typing chemical names.", fill=(226, 232, 240), font=font_subtitle)
    draw.text((80, 455), "Patients simply scan their medicine cap with any phone camera.", fill=(148, 163, 184), font=font_subtitle)
    draw.text((80, 520), "• Instant daily regimen timetable with color-coded risk tiers.", fill=(203, 213, 225), font=font_body)
    draw.text((80, 565), "• High-contrast accessible design for senior vision.", fill=(203, 213, 225), font=font_body)
    draw.text((80, 610), "• One-touch confirmation committed to immutable audit log.", fill=(52, 211, 153), font=font_body)
    
    # Right Live Dashboard Mockup
    paste_mockup(img, img_dashboard, (850, 360, 990, 650), "Live Patient Dashboard — Mrs. Sumitra Kulkarni")
    return img

def scene4_renderer(f, total):
    t = f / total
    img = Image.new("RGBA", (WIDTH, HEIGHT), (11, 15, 25))
    draw = ImageDraw.Draw(img)
    draw_top_nav(draw)
    
    draw.rounded_rectangle([(80, 130), (450, 175)], radius=12, fill=(245, 158, 11, 40), outline=(245, 158, 11), width=1)
    draw.text((98, 142), "VERNACULAR ACCESSIBILITY", fill=(251, 191, 36), font=font_badge)
    
    draw.text((80, 205), "Spoken Warnings in Regional Tongues", fill=(255, 255, 255), font=font_hero)
    draw.text((80, 290), "Marathi (मराठी) • Hindi (हिंदी) • English", fill=(251, 191, 36), font=font_hero)
    
    draw.text((80, 400), "Over 70% of Indian seniors cannot decipher English medical leaflets.", fill=(203, 213, 225), font=font_subtitle)
    draw.text((80, 450), "SAFE CAP⁺ speaks clear life-saving instructions aloud in their mother tongue.", fill=(148, 163, 184), font=font_subtitle)
    
    # Large vernacular audio quote box
    bx, by, bw, bh = 80, 540, 1760, 380
    draw.rounded_rectangle([(bx, by), (bx + bw, by + bh)], radius=24, fill=(24, 32, 54), outline=(245, 158, 11), width=2)
    draw.text((bx + 50, by + 40), "🔊  LIVE AUDIO OUTPUT DEMONSTRATION", fill=(251, 191, 36), font=get_font(FONT_BOLD, 28))
    
    draw.text((bx + 50, by + 120), "\"सावधान. वॉरफेरिन सोबत कॉम्बीफ्लॅम घेऊ नका.\"", fill=(255, 255, 255), font=get_font(FONT_BOLD, 42))
    draw.text((bx + 50, by + 190), "पोटात रक्तस्राव होण्याचा तीव्र धोका आहे. लगेच डॉक्टरांशी संपर्क साधा.", fill=(226, 232, 240), font=get_font(FONT_REGULAR, 34))
    
    draw.rounded_rectangle([(bx + 50, by + 280), (bx + 850, by + 335)], radius=12, fill=(16, 185, 129, 30), outline=(16, 185, 129), width=1)
    draw.text((bx + 70, by + 293), "✓ Zero medical jargon. High-clarity audio for elderly comprehension.", fill=(52, 211, 153), font=get_font(FONT_REGULAR, 20))
    return img

def scene5_renderer(f, total):
    t = f / total
    img = Image.new("RGBA", (WIDTH, HEIGHT), (11, 15, 25))
    draw = ImageDraw.Draw(img)
    draw_top_nav(draw)
    
    draw.rounded_rectangle([(80, 130), (450, 175)], radius=12, fill=(168, 85, 247, 40), outline=(168, 85, 247), width=1)
    draw.text((98, 142), "NEURO-SYMBOLIC AI ENGINE", fill=(192, 132, 252), font=font_badge)
    
    draw.text((80, 205), "Deep Learning Molecular Pharmacology", fill=(255, 255, 255), font=font_hero)
    draw.text((80, 290), "hERG Cardiotoxicity RF + Dual-Stream GNNs", fill=(192, 132, 252), font=font_hero)
    
    # Left specs
    draw.text((80, 390), "• hERG RF Model: ROC-AUC 0.8627 on 655 ChEMBL molecules.", fill=(226, 232, 240), font=font_body)
    draw.text((80, 435), "• 2048-bit Morgan Fingerprint molecular feature vectors.", fill=(226, 232, 240), font=font_body)
    draw.text((80, 480), "• Dual-Stream GSAT GNNs for Tox21 (12 pathways) & ClinTox.", fill=(226, 232, 240), font=font_body)
    draw.text((80, 525), "• Multi-ingredient Fixed-Dose Combination (FDC) deconstruction.", fill=(192, 132, 252), font=font_body)
    draw.text((80, 570), "• Empirically calibrated 95% split-conformal confidence bounds.", fill=(226, 232, 240), font=font_body)
    
    # Right Safety Mockup
    paste_mockup(img, img_safety, (850, 360, 990, 650), "Live Safety Screen — Warfarin + Amiodarone Alert")
    return img

def scene6_renderer(f, total):
    t = f / total
    img = Image.new("RGBA", (WIDTH, HEIGHT), (11, 15, 25))
    draw = ImageDraw.Draw(img)
    draw_top_nav(draw)
    
    draw.rounded_rectangle([(80, 130), (430, 175)], radius=12, fill=(239, 68, 68, 40), outline=(239, 68, 68), width=1)
    draw.text((98, 142), "CAREGIVER SAFETY LOOP", fill=(248, 113, 113), font=font_badge)
    
    draw.text((80, 205), "Real-Time Missed Dose Escalation", fill=(255, 255, 255), font=font_hero)
    draw.text((80, 290), "Server-Sent Events & Firebase Sync", fill=(248, 113, 113), font=font_hero)
    
    draw.text((80, 390), "High-criticality drugs like Warfarin require strict timing.", fill=(203, 213, 225), font=font_subtitle)
    draw.text((80, 440), "A missed high-criticality dose escalates to the caregiver immediately.", fill=(148, 163, 184), font=font_subtitle)
    draw.text((80, 510), "• Instant push to linked caregiver dashboard.", fill=(226, 232, 240), font=font_body)
    draw.text((80, 555), "• Zero patient anxiety; family oversight closes the care loop.", fill=(226, 232, 240), font=font_body)
    draw.text((80, 600), "• Full 30-day adherence heatmaps & dose history.", fill=(52, 211, 153), font=font_body)
    
    # Right Caregiver Mockup
    paste_mockup(img, img_caregiver, (850, 360, 990, 650), "Live Caregiver Terminal — Rahul Kulkarni (Son)")
    return img

def scene7_renderer(f, total):
    t = f / total
    img = Image.new("RGBA", (WIDTH, HEIGHT), (11, 15, 25))
    draw = ImageDraw.Draw(img)
    draw_top_nav(draw)
    
    draw.rounded_rectangle([(80, 130), (430, 175)], radius=12, fill=(56, 189, 248, 40), outline=(56, 189, 248), width=1)
    draw.text((98, 142), "REGULATORY COMPLIANCE", fill=(56, 189, 248), font=font_badge)
    
    draw.text((80, 205), "21 CFR Part 11 Audit Ledger", fill=(255, 255, 255), font=font_hero)
    draw.text((80, 290), "SHA-256 Sequential Hash Chaining", fill=(56, 189, 248), font=font_hero)
    
    bx, by, bw, bh = 80, 380, 1760, 580
    draw.rounded_rectangle([(bx, by), (bx + bw, by + bh)], radius=20, fill=(18, 25, 42), outline=(56, 189, 248), width=2)
    draw.text((bx + 50, by + 40), "CRYPTOGRAPHIC CHAIN VERIFICATION (SQLite WAL)", fill=(56, 189, 248), font=get_font(FONT_BOLD, 26))
    
    blocks = [
        {"id": "Block #10", "act": "DOSE_CONFIRMED (Warfarin 5mg)", "hash": "SHA-256(prev + data)", "status": "VERIFIED INTACT"},
        {"id": "Block #11", "act": "SAFETY_ASSESSMENT (DDI Major)", "hash": "SHA-256(prev + data)", "status": "VERIFIED INTACT"},
        {"id": "Block #12", "act": "CAREGIVER_ALERT (Missed Dose)", "hash": "SHA-256(prev + data)", "status": "VERIFIED INTACT"}
    ]
    for i, b in enumerate(blocks):
        by_card = by + 110 + i * 135
        draw.rounded_rectangle([(bx + 50, by_card), (bx + bw - 50, by_card + 110)], radius=14, fill=(24, 34, 58), outline=(51, 65, 85), width=1)
        draw.text((bx + 80, by_card + 25), b["id"], fill=(56, 189, 248), font=get_font(FONT_BOLD, 22))
        draw.text((bx + 250, by_card + 25), b["act"], fill=(255, 255, 255), font=get_font(FONT_BOLD, 20))
        draw.text((bx + 80, by_card + 65), f"SHA-256 Hash Link: {b['hash']}", fill=(148, 163, 184), font=font_mono)
        draw.text((bx + bw - 320, by_card + 40), f"✓ {b['status']}", fill=(52, 211, 153), font=get_font(FONT_BOLD, 20))
        
    return img

def scene8_renderer(f, total):
    t = f / total
    img = Image.new("RGBA", (WIDTH, HEIGHT), (11, 15, 25))
    draw = ImageDraw.Draw(img)
    draw_top_nav(draw)
    
    draw.rounded_rectangle([(80, 130), (450, 175)], radius=12, fill=(16, 185, 129, 40), outline=(16, 185, 129), width=1)
    draw.text((98, 142), "COMMERCIAL VIABILITY", fill=(52, 211, 153), font=font_badge)
    
    draw.text((80, 205), "Ready for National Scale", fill=(255, 255, 255), font=font_hero)
    draw.text((80, 290), "Hospitals • Pharmacies • Public Health Centers", fill=(52, 211, 153), font=font_hero)
    
    cards = [
        {"title": "Zero New Hardware", "desc": "Uses standard thermal labels on child-resistant bottles."},
        {"title": "< ₹0.50 Unit Cost", "desc": "Scalable across India's public health infrastructure."},
        {"title": "CIIA-6 Category B", "desc": "Pharma, Bio & Chemical Technology / Healthcare Gadgets."},
        {"title": "Live Production", "desc": "Deployed & validated on https://safecap-medguard.web.app"}
    ]
    for i, c in enumerate(cards):
        row = i // 2
        col = i % 2
        cx = 80 + col * 900
        cy = 400 + row * 250
        draw.rounded_rectangle([(cx, cy), (cx + 860, cy + 220)], radius=20, fill=(20, 27, 45), outline=(52, 211, 153), width=2)
        draw.text((cx + 40, cy + 40), c["title"], fill=(52, 211, 153), font=get_font(FONT_BOLD, 30))
        draw.text((cx + 40, cy + 110), c["desc"], fill=(226, 232, 240), font=font_subtitle)
        
    return img

# ==================== MAIN EXECUTION ====================
scenes_config = [
    ("scene1_hook", scene1_renderer),
    ("scene2_solution", scene2_renderer),
    ("scene3_ingestion", scene3_renderer),
    ("scene4_vernacular", scene4_renderer),
    ("scene5_ai_engine", scene5_renderer),
    ("scene6_caregiver", scene6_renderer),
    ("scene7_audit_ledger", scene7_renderer),
    ("scene8_commercialization", scene8_renderer)
]

AUDIO_OVERRIDES = {
    "scene4_vernacular": "scene4_combined.mp3",
    "scene8_commercialization": "scene8_short.mp3",
}

clip_paths = []
for sid, renderer in scenes_config:
    audio_name = AUDIO_OVERRIDES.get(sid, f"{sid}.mp3")
    audio_file = os.path.join(AUDIO_DIR, audio_name)
    duration = get_duration(audio_file)
    clip_path = render_scene(sid, duration, renderer, audio_file)
    clip_paths.append(clip_path)

# Concatenate all clips
concat_list_file = os.path.join(BASE_DIR, "clips_concat.txt")
with open(concat_list_file, "w") as f:
    for cp in clip_paths:
        f.write(f"file '{cp}'\n")

print(f"Concatenating all {len(clip_paths)} clips into final trailer...")
cmd_concat = [
    "ffmpeg", "-y",
    "-f", "concat",
    "-safe", "0",
    "-i", concat_list_file,
    "-c", "copy",
    FINAL_VIDEO
]
subprocess.run(cmd_concat, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
print(f"🎉 FINAL VIDEO READY: {FINAL_VIDEO}")

