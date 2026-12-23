import os, time, json, subprocess, requests

GROQ_KEY = os.environ["GROQ_API_KEY"]
HF_KEY = os.environ["HF_TOKEN"]
TG_TOKEN = os.environ["TELEGRAM_TOKEN"]
BASE_URL = f"https://telegram.org{TG_TOKEN}"

def send_msg(chat_id, text):
    requests.post(f"{BASE_URL}/sendMessage", json={"chat_id": chat_id, "text": text})

def edit_msg(chat_id, msg_id, text):
    requests.post(f"{BASE_URL}/editMessageText", json={"chat_id": chat_id, "message_id": msg_id, "text": text})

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
    res = requests.post("https://groq.com", headers=headers, json=data, timeout=30)
    if res.status_code != 200:
        raise Exception(f"مشكلة في Groq: {res.text}")
    return json.loads(res.json()["choices"][0]["message"]["content"])

def generate_image(prompt, index):
    headers = {"Authorization": f"Bearer {HF_KEY}"}
    api_url = "https://huggingface.co"
    for attempt in range(3):
        res = requests.post(api_url, headers=headers, json={"inputs": prompt}, timeout=60)
        if res.status_code == 200 and len(res.content) > 1000:
            with open(f"scene_{index}.jpg", "wb") as f:
                f.write(res.content)
            return
        time.sleep(10)
    raise Exception(f"فشل رسم المشهد {index+1} من Hugging Face: {res.text[:150]}")

def build_video(chat_id, msg_id, script):
    scenes = script.get("scenes", [])[:4]
    if len(scenes) < 4:
        raise Exception("السيناريو لم ينتج 4 مشاهد كاملة.")
    for i, scene in enumerate(scenes):
        edit_msg(chat_id, msg_id, f"🎨 جاري رسم المشهد ({i+1}/4) بالذكاء الاصطناعي...")
        generate_image(scene, i)
    
    edit_msg(chat_id, msg_id, "🎬 جاري مونتاج وتحريك المشاهد (FFmpeg)...")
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
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise Exception(f"خطأ في دمج الفيديو (FFmpeg): {res.stderr[-200:]}")

def send_video(chat_id, script):
    caption = f"✅ تم الانتهاء!\n\n🎬 {script['title']}\n\n🎵 الكلمات:\n" + "\n".join(script["lyrics"])
    with open("final_short.mp4", "rb") as video:
        requests.post(f"{BASE_URL}/sendVideo", data={"chat_id": chat_id, "caption": caption}, files={"video": video})

def main():
    offset = 0
    end_time = time.time() + 18000  # يعمل لمدة 5 ساعات متواصلة في كل دورة
    while time.time() < end_time:
        try:
            res = requests.get(f"{BASE_URL}/getUpdates", params={"offset": offset, "timeout": 20}, timeout=30).json()
            for update in res.get("result", []):
                offset = update["update_id"] + 1
                msg = update.get("message", {})
                chat_id = msg.get("chat", {}).get("id")
                text = msg.get("text", "").strip()
                if not chat_id or not text:
                    continue
                if text == "/start":
                    send_msg(chat_id, "👋 أهلاً بك في مصنع الشورتس!\n\n✍️ اكتب فكرة الفيديو اللي عايز تعمله دلوقتي (مثلاً: قطة صغيرة بترقص في الفضاء):")
                else:
                    status = requests.post(f"{BASE_URL}/sendMessage", json={"chat_id": chat_id, "text": "⏳ استلمت الفكرة! جاري كتابة السيناريو..."}).json()
                    msg_id = status["result"]["message_id"]
                    try:
                        script = generate_script(text)
                        build_video(chat_id, msg_id, script)
                        edit_msg(chat_id, msg_id, "📤 جاري رفع وإرسال الفيديو ليك...")
                        send_video(chat_id, script)
                        edit_msg(chat_id, msg_id, "🎉 الفيديو جاهز فوق! ابعت فكرة تانية لو حابب.")
                    except Exception as e:
                        edit_msg(chat_id, msg_id, f"❌ توقف التصنيع بسبب خطأ:\n\n{str(e)}")
        except Exception:
            time.sleep(5)

if __name__ == "__main__":
    main()
