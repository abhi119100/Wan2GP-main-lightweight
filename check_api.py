"""Check Wan2GP API parameters"""
from gradio_client import Client

client = Client("http://localhost:7860/")
api_info = client.view_api(return_format="dict")

# Find save_inputs_32
endpoint = api_info.get('named_endpoints', {}).get('/save_inputs_32', {})

print("=== /save_inputs_32 Parameters ===\n")
for i, param in enumerate(endpoint.get('parameters', [])):
    name = param.get('parameter_name', f'param_{i}')
    ptype = param.get('python_type', {})
    component = param.get('component', 'Unknown')
    default = param.get('parameter_default')
    
    # Show type info
    if isinstance(ptype, dict):
        type_str = ptype.get('type', str(ptype))
    else:
        type_str = str(ptype)
    
    print(f"{i+1:2}. [{component}] {name}")
    print(f"    Type: {type_str}")
    print(f"    Default: {default}")
    print()
