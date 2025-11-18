import os
import random
import json
import requests
from dotenv import load_dotenv
import openai
from gtts import gTTS
from moviepy.editor import *
from PIL import Image, ImageDraw, ImageFont
import numpy as np

# ---------------- LOAD KEYS ----------------
load_dotenv()
openai.api_key = os.getenv("OPENAI_API_KEY")
PIXABAY_KEY = os.getenv("PIXABAY_KEY")

# ---------------- PATHS ----------------
DATA_DIR = "data"
VIDEO_DIR = "videos"
STEP_DIR = os.path.join("assets", "steps")
MUSIC_DIR = os.path.join("assets", "music")
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(VIDEO_DIR, exist_ok=True)
os.makedirs(STEP_DIR, exist_ok=True)
os.makedirs(MUSIC_DIR, exist_ok=True)

JSON_FILE = os.path.join(DATA_DIR, "latest_recipe.json")

# ---------------- VIDEO SETTINGS ----------------
VIDEO_WIDTH = 1080
VIDEO_HEIGHT = 1920
FPS = 30
BACKGROUND_COLOR = (245, 245, 245)

# ---------------- INGREDIENTS ----------------
ingredients = [
    "chicken", "beef", "salmon", "tofu", "pasta",
    "shrimp", "mushrooms", "broccoli", "cheese", "tomatoes",
    "avocado", "eggs", "spinach", "peppers", "potatoes"
]

# ---------------- PICK INGREDIENT ----------------
def pick_ingredient():
    return random.choice(ingredients)

# ---------------- GENERATE RECIPE ----------------
def generate_recipe(ingredient):
    prompt = f"""
    You are a TikTok food creator.
    Write a short recipe using {ingredient}.
    Rules:
    - Output JSON only
    - Keys: title, steps, voiceover, overlay_caption
    - Title: catchy, max 6 words
    - steps: exactly 3 REAL cooking steps (<15 words each)
    - voiceover: intro + 3 short lines (match steps, casual TikTok tone)
    - overlay_caption: catchy caption like '🔥 {ingredient} in 3 mins'
    
    Example format:
    {{
      "title": "Cheesy Egg Toast",
      "steps": [
        "Crack eggs into buttered pan.",
        "Scramble gently, season with salt.",
        "Top on toast with melted cheese."
      ],
      "voiceover": [
        "Let’s make eggs TikTok style!",
        "Step 1: Crack them in butter.",
        "Step 2: Scramble and season.",
        "Step 3: Serve cheesy and hot!"
      ],
      "overlay_caption": "🔥 Eggs in 3 mins"
    }}
    """
    try:
        response = openai.chat.completions.create(
            model="gpt-5-mini",
            messages=[{"role": "user", "content": prompt}],
            max_completion_tokens=400
        )
        content = response.choices[0].message.content.strip()
        recipe = json.loads(content)
    except Exception:
        recipe = {
            "title": f"{ingredient.title()} Recipe",
            "steps": [
                f"Heat pan, add {ingredient}.",
                f"Season {ingredient} while cooking.",
                f"Serve {ingredient} hot and ready!"
            ],
            "voiceover": [
                f"Let’s cook {ingredient} TikTok style!",
                f"Step 1: Heat the pan and add {ingredient}.",
                f"Step 2: Season while it cooks.",
                f"Step 3: Serve hot and enjoy!"
            ],
            "overlay_caption": f"🔥 {ingredient.title()} in 3 mins"
        }
    return recipe

# ---------------- PIXABAY IMAGE FETCH ----------------
def fetch_pixabay_image(query, save_path):
    if not PIXABAY_KEY:
        print("⚠️ No Pixabay key found, skipping image fetch.")
        return False
    url = f"https://pixabay.com/api/?key={PIXABAY_KEY}&q={query}&image_type=photo&orientation=vertical&per_page=5"
    try:
        response = requests.get(url).json()
    except Exception:
        print("⚠️ Pixabay request failed, skipping image.")
        return False
    if response.get("hits"):
        image_url = random.choice(response["hits"])["largeImageURL"]
        r = requests.get(image_url)
        with open(save_path, "wb") as f:
            f.write(r.content)
        print(f"✅ Downloaded image for '{query}' -> {save_path}")
        return True
    else:
        print(f"⚠️ No Pixabay image found for '{query}'.")
        return False

# ---------------- PIXABAY MUSIC FETCH ----------------
def fetch_pixabay_music():
    if not PIXABAY_KEY:
        print("⚠️ No Pixabay key found, skipping music fetch.")
        return None
    url = f"https://pixabay.com/api/?key={PIXABAY_KEY}&media_type=audio&per_page=50"
    try:
        data = requests.get(url).json()
    except:
        print("⚠️ Pixabay music fetch failed.")
        return None
    hits = data.get("hits", [])
    if not hits:
        return None
    track = random.choice(hits)
    music_url = track.get("audio")
    if not music_url:
        return None
    music_path = os.path.join(MUSIC_DIR, "bg_music.mp3")
    music_data = requests.get(music_url).content
    with open(music_path, "wb") as f:
        f.write(music_data)
    print(f"✅ Downloaded music -> {music_path}")
    return music_path

# ---------------- VOICEOVER ----------------
def create_voiceover_clips(voice_lines):
    clips = []
    start_time = 0
    audio_files = []
    for i, line in enumerate(voice_lines):
        audio_path = os.path.join(VIDEO_DIR, f"voice_{i}.mp3")
        tts = gTTS(text=line, lang="en")
        tts.save(audio_path)
        audio_files.append(audio_path)
        clip = AudioFileClip(audio_path).set_start(start_time)
        clips.append(clip)
        start_time += clip.duration
    final_audio = CompositeAudioClip(clips)
    return final_audio, audio_files

# ---------------- PILLOW TEXT CLIP ----------------
def make_text_clip(text, duration, fontsize=70, color="white",
                   bg_color="black", position=("center", "center")):
    img = Image.new("RGBA", (VIDEO_WIDTH, 200), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", fontsize)
    except:
        font = ImageFont.load_default()
    bbox = draw.textbbox((0, 0), text, font=font)
    w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
    x = (VIDEO_WIDTH - w) // 2
    y = (200 - h) // 2
    if bg_color:
        draw.rectangle([(0, 0), (VIDEO_WIDTH, 200)], fill=bg_color)
    draw.text((x, y), text, font=font, fill=color)
    frame = np.array(img)
    clip = ImageClip(frame).set_duration(duration).set_position(position)
    return clip

# ---------------- GENERATE VIDEO ----------------
def generate_video(recipe):
    title = recipe["title"]
    steps = recipe["steps"]
    voiceover_lines = recipe["voiceover"]
    overlay_caption = recipe["overlay_caption"]
    ingredient = title.split()[0].lower()

    # Voiceover
    final_audio, _ = create_voiceover_clips(voiceover_lines)

    # Music
    music_path = fetch_pixabay_music()
    if music_path:
        music_clip = AudioFileClip(music_path).volumex(0.15).set_duration(final_audio.duration)
        final_audio = CompositeAudioClip([final_audio, music_clip])

    # Background
    base_clip = ColorClip((VIDEO_WIDTH, VIDEO_HEIGHT), color=BACKGROUND_COLOR, duration=final_audio.duration)

    # Title text
    intro_duration = AudioFileClip(os.path.join(VIDEO_DIR, "voice_0.mp3")).duration
    title_clip = make_text_clip(title, intro_duration, fontsize=90, color="black", bg_color=None,
                                position=("center", "center"))

    # Steps
    step_clips = []
    step_start = intro_duration
    for i, step in enumerate(steps):
        step_audio_path = os.path.join(VIDEO_DIR, f"voice_{i+1}.mp3")
        step_duration = AudioFileClip(step_audio_path).duration

        step_txt = make_text_clip(f"Step {i+1}: {step}", step_duration, fontsize=65,
                                  color="white", bg_color="black", position=("center", "bottom"))
        step_txt = step_txt.set_start(step_start)
        step_clips.append(step_txt)

        # Try to fetch step image
        step_file_img = os.path.join(STEP_DIR, f"{ingredient}_step{i+1}.jpg")
        if not os.path.exists(step_file_img):
            fetch_pixabay_image(f"{ingredient} {step}", step_file_img)
        if os.path.exists(step_file_img):
            img_clip = (ImageClip(step_file_img)
                        .set_duration(step_duration)
                        .resize((VIDEO_WIDTH, VIDEO_HEIGHT))
                        .set_start(step_start))
            step_clips.append(img_clip)

        step_start += step_duration

    # Overlay caption
    caption_clip = make_text_clip(overlay_caption, final_audio.duration,
                                  fontsize=80, color="white", bg_color="black",
                                  position=("center", VIDEO_HEIGHT - 200))

    # Combine
    video = CompositeVideoClip([base_clip, title_clip, caption_clip] + step_clips)
    video = video.set_audio(final_audio).set_duration(final_audio.duration)

    # Export
    safe_title = title.replace(' ', '_').replace('/', '_')
    output_file = os.path.join(VIDEO_DIR, f"{safe_title}_tiktok.mp4")
    video.write_videofile(output_file, fps=FPS, codec="libx264", audio_codec="aac")
    print(f"✅ Video generated: {output_file}")

# ---------------- MAIN ----------------
def main():
    print("🎬 Dream-Cook Agent for TikTok")
    ingredient = pick_ingredient()
    print(f"Picked ingredient: {ingredient}")

    recipe = generate_recipe(ingredient)
    print("\nRecipe generated:", recipe)

    with open(JSON_FILE, "w", encoding="utf-8") as f:
        json.dump(recipe, f, indent=2, ensure_ascii=False)
    print(f"✅ Recipe saved to {JSON_FILE}")

    print("🎥 Generating TikTok video...")
    generate_video(recipe)

if __name__ == "__main__":
    main()
