import os
import requests
import json
import subprocess

GROQ_KEY = os.environ["GROQ_API_KEY"]
HF_KEY = os.environ["HF_TOKEN"]
TG_TOKEN = os.environ["TELEGRAM_TOKEN"]

def get_latest_idea():
    url = f"https://telegram.org{TG_TOKEN}/getUpdates"
    res = requests.get(url).json()
    if not res.get("result"):
        return None, None
    for update in reversed(res["result"]):
        if "message" in update and "text" in update["message"]:
            return update["message"]["chat"]["id"], update["message"]["text"]
    return None, None

def generate_script(idea):
    headers = {"Authorization": f"Bearer {GROQ_KEY}", "Content-Type": "application/json"}
    prompt = f"""Create a 10-second viral kids short song script about: {idea}.
    Return ONLY valid JSON with:
    - "title": catchy YouTube Shorts title with #shorts #kids #cartoon
    - "lyrics": 4 very short rhyming lines
    - "scenes": list of 4 colorful 3D Disney Pixar style image prompts (vertical 9:16, vibrant colors, cute characters, no text)"""
    data = {
        "model": "llama-3.3-70b-versatile",
        "messages": [{"role": "user", "content": prompt}],
        "response_format": {"type": "json_object"}
    }
    res = requests.post("https://groq.com", headers=headers, json=data).json()
    return json.loads(res["choices"][0]["message"]["content"])

def generate_image(prompt, index):
    headers = {"Authorization": f"Bearer {HF_KEY}"}
    api_url = "https://huggingface.co"
    res = requests.post(api_url, headers=headers, json={"inputs": prompt})
    with open(f"scene_{index}.jpg", "wb") as f:
        f.write(res.content)

def build_video(script):
    for i, scene in enumerate(script["scenes"][:4]):
        generate_image(scene, i)
    
    cmd = [
        "ffmpeg", "-y",
        "-loop", "1", "-t", "2.5", "-i", "scene_0.jpg",
        "-loop", "1", "-t", "2.5", "-i", "scene_1.jpg",
        "-loop", "1", "-t", "2.5", "-i", "scene_2.jpg",
        "-loop", "1", "-t", "2.5", "-i", "scene_3.jpg",
        "-filter_complex",
        "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,zoompan=z='min(zoom+0.002,1.5)':d=62:s=1080x1920[v0];"
        "[1:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,zoompan=z='min(zoom+0.002,1.5)':d=62:s=1080x1920[v1];"
        "[2:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,zoompan=z='min(zoom+0.002,1.5)':d=62:s=1080x1920[v2];"
        "[3:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,zoompan=z='min(zoom+0.002,1.5)':d=62:s=1080x1920[v3];"
        "[v0][v1][v2][v3]concat=n=4:v=1:a=0[outv]",
        "-map", "[outv]", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30", "final_short.mp4"
    ]
    subprocess.run(cmd, check=True)

def send_to_telegram(chat_id, script):
    url = f"https://telegram.org{TG_TOKEN}/sendVideo"
    caption = f"🎬 {script['title']}\n\n🎵 الكلمات:\n" + "\n".join(script["lyrics"])
    with open("final_short.mp4", "rb") as video:
        requests.post(url, data={"chat_id": chat_id, "caption": caption}, files={"video": video})

if __name__ == "__main__":
    chat_id, idea = get_latest_idea()
    if chat_id:
        script = generate_script(idea)
        build_video(script)
        send_to_telegram(chat_id, script)
