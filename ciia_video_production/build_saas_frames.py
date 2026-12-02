import os
import math
from PIL import Image, ImageDraw, ImageFont, ImageFilter

OUTPUT_DIR = "/home/gaurav/Desktop/gaurav code /Project/MedGuard-AI/ciia_video_production/rendered_frames"
os.makedirs(OUTPUT_DIR, exist_ok=True)

WIDTH = 1920
HEIGHT = 1080

FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REGULAR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"

def get_font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except:
        return ImageFont.load_default()

font_hero = get_font(FONT_BOLD, 72)
font_title = get_font(FONT_BOLD, 54)
font_subtitle = get_font(FONT_REGULAR, 32)
font_body = get_font(FONT_REGULAR, 26)
font_badge = get_font(FONT_BOLD, 22)
font_mono = get_font(FONT_MONO, 28)
font_stat_num = get_font(FONT_BOLD, 68)
font_stat_lbl = get_font(FONT_REGULAR, 20)

ASSETS_DIR = "/home/gaurav/Desktop/gaurav code /Project/MedGuard-AI/frontend/public/assets"
SCREENS_DIR = os.path.join(ASSETS_DIR, "screens")

img_dashboard = Image.open(os.path.join(SCREENS_DIR, "dashboard.png")).convert("RGBA") if os.path.exists(os.path.join(SCREENS_DIR, "dashboard.png")) else None
img_safety = Image.open(os.path.join(SCREENS_DIR, "safety.png")).convert("RGBA") if os.path.exists(os.path.join(SCREENS_DIR, "safety.png")) else None
img_caregiver = Image.open(os.path.join(SCREENS_DIR, "caregiver.png")).convert("RGBA") if os.path.exists(os.path.join(SCREENS_DIR, "caregiver.png")) else None

print("Loaded app screenshots successfully!")

def draw_gradient_background(draw, t, color_theme="emerald"):
    # SaaS dark canvas with soft glowing radial gradients
    # Themes: emerald (MedGuard primary), crimson (Danger/Alert), indigo (Tech/AI)
    bg_base = (11, 15, 25) # Dark rich slate
    draw.rectangle([(0, 0), (WIDTH, HEIGHT)], fill=bg_base)
    
    # Subtly shifting gradient orb
    cx = int(WIDTH * (0.5 + 0.15 * math.sin(t * 1.5)))
    cy = int(HEIGHT * (0.4 + 0.1 * math.cos(t * 1.2)))
    
    if color_theme == "emerald":
        glow_color = (16, 185, 129, 35) # Emerald
    elif color_theme == "crimson":
        glow_color = (239, 68, 68, 40) # Crimson alert
    elif color_theme == "cyan":
        glow_color = (6, 182, 212, 35) # Cyan
    else:
        glow_color = (99, 102, 241, 35) # Indigo
        
    glow = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow)
    radius = 550
    glow_draw.ellipse([(cx - radius, cy - radius), (cx + radius, cy + radius)], fill=glow_color)
    glow = glow.filter(ImageFilter.GaussianBlur(120))
    return glow

def draw_top_navbar(draw):
    # Sleek frosted SaaS header
    draw.rectangle([(80, 40), (WIDTH - 80, 100)], fill=(20, 27, 45, 200))
    draw.rounded_rectangle([(80, 40), (WIDTH - 80, 100)], radius=16, outline=(45, 60, 90), width=1)
    
    # Logo & Brand
    draw.ellipse([(105, 55), (135, 85)], fill=(16, 185, 129))
    draw.text((150, 56), "SAFE CAP⁺", fill=(255, 255, 255), font=get_font(FONT_BOLD, 26))
    draw.text((310, 60), "|   MedGuard-AI", fill=(148, 163, 184), font=get_font(FONT_REGULAR, 22))
    
    # Competition Badge
    badge_x = WIDTH - 460
    draw.rounded_rectangle([(badge_x, 50), (WIDTH - 105, 90)], radius=20, fill=(30, 41, 65), outline=(56, 189, 248), width=1)
    draw.text((badge_x + 20, 58), "🏛️  CIIA-6 National Innovation Submission", fill=(56, 189, 248), font=font_badge)

def render_scene1_frame(frame_idx, total_frames):
    t = frame_idx / total_frames
    img = Image.new("RGBA", (WIDTH, HEIGHT))
    draw = ImageDraw.Draw(img)
    glow = draw_gradient_background(draw, t, color_theme="crimson")
    img.paste(Image.alpha_composite(Image.new("RGBA", (WIDTH, HEIGHT), (11, 15, 25)), glow), (0, 0))
    draw = ImageDraw.Draw(img)
    draw_top_navbar(draw)
    
    # Main Headline with dynamic slide & fade
    y_offset = int(20 * math.sin(t * math.pi))
    draw.rounded_rectangle([(80, 160), (380, 205)], radius=12, fill=(239, 68, 68, 40), outline=(239, 68, 68), width=1)
    draw.text((100, 172), "THE SILENT CRISIS", fill=(248, 113, 113), font=font_badge)
    
    draw.text((80, 230 - y_offset), "5 Million Geriatric Patients.", fill=(255, 255, 255), font=font_hero)
    draw.text((80, 320 - y_offset), "Zero Active Protection.", fill=(239, 68, 68), font=font_hero)
    
    draw.text((80, 440), "Standard prescription bottles are passive plastic containers.", fill=(203, 213, 225), font=font_subtitle)
    draw.text((80, 490), "Health apps act as simple alarms—failing to detect fatal drug-drug interactions.", fill=(148, 163, 184), font=font_subtitle)
    
    # 3 Stat Cards (SaaS Motion Bento Box)
    cards = [
        {"num": "5 to 8", "lbl": "Daily Prescriptions per Patient", "color": (248, 113, 113)},
        {"num": "₹18,000 Cr", "lbl": "Annual Indian Healthcare Burden", "color": (251, 146, 60)},
        {"num": "1.3M+", "lbl": "Preventable Adverse Drug Events", "color": (239, 68, 68)}
    ]
    for i, c in enumerate(cards):
        cx = 80 + i * 590
        cy = 620
        draw.rounded_rectangle([(cx, cy), (cx + 560, cy + 240)], radius=20, fill=(24, 32, 54), outline=(51, 65, 85), width=2)
        draw.text((cx + 40, cy + 35), c["num"], fill=c["color"], font=font_stat_num)
        draw.text((cx + 40, cy + 135), c["lbl"], fill=(226, 232, 240), font=font_subtitle)
        draw.rounded_rectangle([(cx + 40, cy + 195), (cx + 300, cy + 198)], radius=2, fill=c["color"])
        
    return img

print("Scene 1 renderer prepared!")
