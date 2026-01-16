"""Full workflow: Save settings + Trigger generation"""
from gradio_client import Client

client = Client("http://localhost:7860/")

# Step 1: Get defaults and save settings with custom prompt
print("Step 1: Saving settings with custom prompt...")
api_info = client.view_api(return_format="dict")
endpoint = api_info.get('named_endpoints', {}).get('/save_inputs', {})
params = endpoint.get('parameters', [])

args = []
for param in params:
    name = param.get('parameter_name')
    default = param.get('parameter_default')
    if name == 'prompt':
        args.append("A beautiful sunset over the ocean, cinematic, 4K")
    else:
        args.append(default)

try:
    result = client.predict(*args, api_name="/save_inputs")
    print(f"Settings saved: {result}")
except Exception as e:
    print(f"Error saving settings: {e}")

# Step 2: Trigger generation
print("\nStep 2: Triggering generation with /process_prompt_and_add_tasks...")
try:
    result = client.predict(
        0,           # current_gallery_tab
        "t2v_1.3B",  # model_choice
        api_name="/process_prompt_and_add_tasks"
    )
    print(f"Generation triggered: {result}")
except Exception as e:
    print(f"Error: {e}")

print("\n✅ Check Wan2GP terminal for generation progress!")
