"""
Wan2GP Text-to-Video UI - Phase 2 Enhanced
Features: Prompt templates, Quality presets, Randomize seed, Platform resolutions
"""

import gradio as gr
import httpx
import time
import random
from pathlib import Path

# API Server URL
API_SERVER = "http://localhost:8005"

# ============== PRESETS ==============

PROMPT_TEMPLATES = {
    "-- Select Template --": "",
    "🎬 Cinematic": "cinematic shot, dramatic lighting, film grain, shallow depth of field, 4K, professional cinematography",
    "🎨 Anime": "anime style, vibrant colors, detailed animation, Studio Ghibli inspired, smooth motion",
    "📷 Realistic": "photorealistic, natural lighting, high detail, 8K resolution, lifelike motion",
    "🌌 Sci-Fi": "futuristic, neon lights, cyberpunk aesthetic, holographic elements, sci-fi atmosphere",
    "🏞️ Nature": "beautiful nature scene, golden hour lighting, serene atmosphere, wildlife documentary style",
    "🎭 Abstract": "abstract art, flowing shapes, vibrant colors, artistic motion, creative visualization",
    "👤 Portrait": "portrait shot, soft lighting, bokeh background, professional photography, detailed features",
    "🏙️ Urban": "urban cityscape, street photography, dynamic movement, modern architecture, city life",
}

RESOLUTION_PRESETS = [
    ("832x480", "🖥️ Landscape 16:9"),
    ("480x832", "📱 Portrait 9:16 (TikTok/Reels)"),
    ("720x720", "⬛ Square (Instagram)"),
    ("832x624", "🖼️ Landscape 4:3"),
    ("624x832", "🖼️ Portrait 3:4"),
    ("512x512", "⬛ Square Small"),
]

# ============== FUNCTIONS ==============

def check_api_server():
    try:
        response = httpx.get(f"{API_SERVER}/", timeout=2)
        return response.status_code == 200
    except:
        return False

def apply_template(template_name):
    """Apply a prompt template"""
    return PROMPT_TEMPLATES.get(template_name, "")

def apply_quality_preset(preset):
    """Apply quality preset - returns (steps, guidance)"""
    presets = {
        "⚡ Draft (Fast)": (15, 4.0),
        "⚖️ Standard": (30, 5.0),
        "✨ High Quality": (50, 6.0),
    }
    return presets.get(preset, (30, 5.0))

def randomize_seed():
    """Generate a random seed"""
    return random.randint(1, 2147483647)

def get_char_count(text):
    """Get character count for prompt"""
    return f"{len(text)} characters"

def generate_video(
    prompt: str,
    resolution_label: str,
    video_length: int,
    seed: int,
    num_inference_steps: int,
    guidance_scale: float,
    negative_prompt: str,
    randomize: bool,
    progress=gr.Progress()
):
    """Handle video generation request"""
    if not prompt.strip():
        return "❌ Please enter a prompt", None, ""
    
    if not check_api_server():
        return "❌ API server not running. Start it with: python api_server.py", None, ""
    
    # Extract resolution value from label
    resolution = resolution_label.split()[0] if resolution_label else "832x480"
    
    # Handle seed
    actual_seed = randomize_seed() if randomize or seed == -1 else int(seed)
    
    progress(0, desc="Starting generation...")
    
    try:
        response = httpx.post(
            f"{API_SERVER}/generate",
            json={
                "prompt": prompt,
                "negative_prompt": negative_prompt,
                "resolution": resolution,
                "video_length": int(video_length),
                "seed": actual_seed,
                "num_inference_steps": int(num_inference_steps),
                "guidance_scale": float(guidance_scale),
                "model": "t2v_1.3B"
            },
            timeout=30
        )
        
        if response.status_code != 200:
            return f"❌ API Error: {response.text}", None, ""
        
        job = response.json()
        job_id = job["job_id"]
        
    except Exception as e:
        return f"❌ Failed to submit job: {str(e)}", None, ""
    
    progress(0.1, desc="Job submitted, generating...")
    
    max_wait = 600
    poll_interval = 2
    elapsed = 0
    
    while elapsed < max_wait:
        time.sleep(poll_interval)
        elapsed += poll_interval
        
        try:
            response = httpx.get(f"{API_SERVER}/status/{job_id}", timeout=10)
            status = response.json()
            
            prog = status.get("progress", 0)
            msg = status.get("message", "Processing...")
            progress(prog, desc=msg)
            
            if status["status"] == "completed":
                video_path = status.get("video_path")
                video_url = f"{API_SERVER}/video/{job_id}"
                
                if video_path:
                    # Try multiple path resolutions
                    video_abs_path = None
                    paths_to_try = [
                        Path(video_path),  # As-is
                        Path(__file__).parent.parent / "Wan2GP-main" / video_path,  # Relative to wan2gp_client
                        Path("c:/Users/Mixer/Downloads/Wan2GP-main/Wan2GP-main") / video_path,  # Absolute base
                        Path("c:/Users/Mixer/Downloads/Wan2GP-main/Wan2GP-main/outputs") / Path(video_path).name,  # Just filename in outputs
                    ]
                    
                    for p in paths_to_try:
                        if p.exists():
                            video_abs_path = p
                            break
                    
                    if video_abs_path and video_abs_path.exists():
                        result = f"""✅ **Video Generated Successfully!**

📁 **File:** `{video_abs_path.name}`
⏱️ **Time:** {elapsed}s | 🎲 **Seed:** {actual_seed}

**Settings:** {resolution} | {int(video_length)} frames | {int(num_inference_steps)} steps
"""
                        return result, str(video_abs_path), video_url
                    else:
                        return f"✅ Complete but video not found. Tried: {video_path}", None, video_url
                else:
                    return f"✅ Complete but no video path returned", None, video_url
            
            elif status["status"] == "failed":
                return f"❌ Failed: {status.get('message', 'Unknown error')}", None, ""
                
        except:
            pass
    
    return f"⏱️ Timed out after {max_wait}s", None, ""


# ============== UI ==============

with gr.Blocks(
    title="Wan2GP Video Generator",
    theme=gr.themes.Soft()
) as demo:
    
    gr.Markdown("""
    # 🎬 Wan2GP Text-to-Video Generator
    *Transform your ideas into videos with AI*
    """)
    
    with gr.Row():
        # ===== LEFT COLUMN - Controls =====
        with gr.Column(scale=1):
            
            # Prompt Section
            gr.Markdown("### 📝 Prompt")
            
            with gr.Row():
                template_dropdown = gr.Dropdown(
                    label="Template",
                    choices=list(PROMPT_TEMPLATES.keys()),
                    value="-- Select Template --",
                    scale=2
                )
                char_count = gr.Textbox(
                    label="Length",
                    value="0 characters",
                    interactive=False,
                    scale=1
                )
            
            prompt = gr.Textbox(
                label="Describe your video",
                placeholder="A majestic eagle soaring over snow-capped mountains at sunset...",
                lines=4,
                elem_classes=["prompt-box"]
            )
            
            with gr.Accordion("➖ Negative Prompt", open=False):
                negative_prompt = gr.Textbox(
                    label="What to avoid",
                    placeholder="blurry, low quality, distorted...",
                    lines=2
                )
            
            # Quality Presets
            gr.Markdown("### ⚡ Quality Preset")
            with gr.Row():
                quality_draft = gr.Button("⚡ Draft", size="sm", elem_classes=["preset-btn"])
                quality_standard = gr.Button("⚖️ Standard", size="sm", variant="primary", elem_classes=["preset-btn"])
                quality_high = gr.Button("✨ High", size="sm", elem_classes=["preset-btn"])
            
            # Settings
            gr.Markdown("### ⚙️ Settings")
            
            resolution = gr.Dropdown(
                label="Resolution",
                choices=[f"{r[0]} {r[1]}" for r in RESOLUTION_PRESETS],
                value=f"{RESOLUTION_PRESETS[0][0]} {RESOLUTION_PRESETS[0][1]}"
            )
            
            video_length = gr.Slider(
                label="Video Length",
                minimum=41, maximum=161, value=81, step=40,
                info="41≈2.5s | 81≈5s | 121≈7.5s | 161≈10s"
            )
            
            with gr.Row():
                num_inference_steps = gr.Slider(
                    label="Steps",
                    minimum=10, maximum=50, value=30, step=5
                )
                guidance_scale = gr.Slider(
                    label="Guidance",
                    minimum=1.0, maximum=10.0, value=5.0, step=0.5
                )
            
            with gr.Row():
                seed = gr.Number(label="Seed", value=-1, precision=0, scale=2)
                randomize_toggle = gr.Checkbox(label="🎲 Random", value=True, scale=1)
                randomize_btn = gr.Button("🔄", size="sm", scale=1)
            
            # Generate Button
            generate_btn = gr.Button(
                "🎬 Generate Video",
                variant="primary",
                size="lg",
                elem_classes=["generate-btn"]
            )
        
        # ===== RIGHT COLUMN - Output =====
        with gr.Column(scale=1):
            gr.Markdown("### 🎥 Output")
            
            video_output = gr.Video(
                label="Generated Video",
                interactive=False,
                height=400
            )
            
            status_output = gr.Markdown(
                value="*Ready to generate...*"
            )
            
            with gr.Row():
                download_link = gr.Textbox(
                    label="📥 Download URL",
                    interactive=False,
                    scale=3
                )
    
    # ===== EVENT HANDLERS =====
    
    # Template selection
    template_dropdown.change(
        fn=apply_template,
        inputs=[template_dropdown],
        outputs=[prompt]
    )
    
    # Character count
    prompt.change(
        fn=get_char_count,
        inputs=[prompt],
        outputs=[char_count]
    )
    
    # Quality presets
    quality_draft.click(
        fn=lambda: (15, 4.0),
        outputs=[num_inference_steps, guidance_scale]
    )
    quality_standard.click(
        fn=lambda: (30, 5.0),
        outputs=[num_inference_steps, guidance_scale]
    )
    quality_high.click(
        fn=lambda: (50, 6.0),
        outputs=[num_inference_steps, guidance_scale]
    )
    
    # Randomize seed
    randomize_btn.click(
        fn=randomize_seed,
        outputs=[seed]
    )
    
    # Generate
    generate_btn.click(
        fn=generate_video,
        inputs=[
            prompt, resolution, video_length, seed,
            num_inference_steps, guidance_scale,
            negative_prompt, randomize_toggle
        ],
        outputs=[status_output, video_output, download_link]
    )


if __name__ == "__main__":
    print(f"\n{'='*50}")
    print("🎬 Wan2GP Text-to-Video Generator - Phase 2")
    print(f"{'='*50}")
    print(f"API Server: {API_SERVER}")
    print(f"{'='*50}\n")
    
    # Allow Gradio to access the outputs folder
    outputs_path = "C:/Users/Mixer/Downloads/Wan2GP-main/Wan2GP-main/outputs"
    
    demo.launch(
        server_name="0.0.0.0",
        server_port=7865,
        share=False,
        allowed_paths=[outputs_path]
    )
