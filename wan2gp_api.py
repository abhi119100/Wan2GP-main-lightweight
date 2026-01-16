"""
Wan2GP API Client Wrapper
Simplified client for Text-to-Video generation via Wan2GP's Gradio API
"""

from gradio_client import Client


class Wan2GPClient:
    """Simple client to interact with Wan2GP's Gradio API"""
    
    def __init__(self, server_url: str = "http://localhost:7860"):
        """
        Initialize the Wan2GP client
        
        Args:
            server_url: URL of the Wan2GP server (default: http://localhost:7860)
        """
        self.server_url = server_url.rstrip("/")
        self.client = Client(self.server_url)
        self._api_defaults = None
        self._param_names = None
    
    def _get_api_defaults(self):
        """Fetch and cache the exact default values from the API"""
        if self._api_defaults is None:
            api_info = self.client.view_api(return_format="dict")
            endpoint = api_info.get('named_endpoints', {}).get('/save_inputs', {})
            params = endpoint.get('parameters', [])
            
            self._api_defaults = []
            self._param_names = []
            for param in params:
                self._param_names.append(param.get('parameter_name'))
                self._api_defaults.append(param.get('parameter_default'))
        
        return self._api_defaults.copy(), self._param_names
    
    def generate_video(
        self,
        prompt: str,
        resolution: str = None,
        video_length: int = None,
        seed: int = None,
        num_inference_steps: int = None,
        guidance_scale: float = None,
        negative_prompt: str = None
    ) -> dict:
        """
        Generate a video from text prompt
        
        Args:
            prompt: Text description of the video to generate
            resolution: Video resolution (e.g., "832x480", "480x832", "720x720")
            video_length: Number of frames (16 frames = 1 second at 16fps)
            seed: Random seed (-1 for random)
            num_inference_steps: Number of denoising steps (higher = better quality, slower)
            guidance_scale: CFG scale (higher = more prompt adherence)
            negative_prompt: What to avoid in the video
            
        Returns:
            dict with 'success', 'message', and 'result' keys
        """
        try:
            # Get exact defaults from API
            args, param_names = self._get_api_defaults()
            
            # Override only the parameters we want to change
            overrides = {
                'prompt': prompt,
            }
            if negative_prompt is not None:
                overrides['negative_prompt'] = negative_prompt
            if resolution is not None:
                overrides['resolution'] = resolution
            if video_length is not None:
                overrides['video_length'] = float(video_length)
            if seed is not None:
                overrides['seed'] = float(seed)
            if num_inference_steps is not None:
                overrides['num_inference_steps'] = float(num_inference_steps)
            if guidance_scale is not None:
                overrides['guidance_scale'] = float(guidance_scale)
            
            # Apply overrides
            for i, name in enumerate(param_names):
                if name in overrides:
                    args[i] = overrides[name]
            
            # Call the API with positional arguments
            result = self.client.predict(*args, api_name="/save_inputs")
            
            return {
                "success": True,
                "message": "Settings saved successfully. Use Wan2GP UI to generate.",
                "result": result
            }
            
        except Exception as e:
            return {
                "success": False,
                "message": f"Error: {str(e)}",
                "result": None
            }
    
    def get_video_url(self, file_path: str) -> str:
        """
        Convert a local file path to a URL accessible via Gradio's file serving
        
        Args:
            file_path: Local path to the video file
            
        Returns:
            URL to access the video
        """
        return f"{self.server_url}/file={file_path}"


# Quick test function
if __name__ == "__main__":
    client = Wan2GPClient()
    print(f"Connected to Wan2GP at {client.server_url}")
    print("Client ready for video generation!")
