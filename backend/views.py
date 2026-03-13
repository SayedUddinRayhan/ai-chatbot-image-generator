import base64
from email.mime import message
import json
import uuid

from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from .models import ChatMessage, GenerateImage
from backend.models import ChatMessage
import requests
from django.core.files.base import ContentFile
import requests
import json
import uuid
import base64

# Create your views here.


def chat_view(request):
    session_id = request.session.get('chat_session_id')

    # If no session ID exists, create a new one

    if not session_id:
        session_id = str(uuid.uuid4())
        request.session['chat_session_id'] = session_id
    
    messages = ChatMessage.objects.filter(session_id=session_id)

    context = {
        'session_id': session_id,
        'messages': messages,
    }
    return render(request, 'chat.html', context)

@csrf_exempt
def send_message(request):

    "handle incoming message from user and return response from assistant"

    if request.method == 'POST':
        try:
            data=json.loads(request.body)
            user_message = data.get('message', '').strip()
            session_id = request.session.get('chat_session_id')

            if not user_message:
                return JsonResponse({'error': 'Message cannot be empty'}, status=400)
            
            # Limit message length to 5000 characters
            if len(user_message) > 5000:
                return JsonResponse({'error': 'Message too long'}, status=400)
            
            # Save user message to database
            ChatMessage.objects.create(
                session_id=session_id,
                role='user',
                message=user_message
            )

            # Get conversation history for context
            history = ChatMessage.objects.filter(session_id=session_id).order_by('timestamp')

            #Build messages list for OpenRouter API

            api_messages = [
                {
                    "role": "system",
                    "content": """You are a helpful and friendly ecommerce customer service assistant. 
                    You help customers with:
                    - Product inquiries and recommendations
                    - Order tracking and status updates
                    - Returns and refunds
                    - Shipping information
                    - Payment issues
                    - General product questions
                    
                    Be professional, courteous, and helpful. Provide clear and concise answers.
                    If you don't have specific information, offer to connect them with a human agent."""
                }
            ]

            # Add conversation history to messages list
            for msg in history:
                api_messages.append({
                    "role": msg.role,
                    "content": msg.message
                })
            # Call OpenRouter API to get assistant response

            response = requests.post(
                url="https://openrouter.ai/api/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
                    "Content-Type": "application/json"
                },
                json={
                    "model": "allenai/olmo-3.1-32b-instruct",  # Free open source model
                    "messages": api_messages,
                    "temperature": 0.7,
                    "max_tokens": 2000,  # Increased for better responses
                }
            )

            if response.status_code == 200:
                ai_response = response.json()
                assistant_message = ai_response['choices'][0]['message']['content'].strip()

                # Limit assistant message to 5000 characters
                if len(assistant_message) > 5000:
                    assistant_message = assistant_message[:5000] + "..."

                # Save assistant message
                ChatMessage.objects.create(
                    session_id=session_id,
                    role='assistant',
                    message=assistant_message
                )
                return JsonResponse({
                    'success': True,
                    'message': assistant_message,
                    'session_id': session_id
                })
            else:
                return JsonResponse({
                    'error': f'API Error: {response.status_code}',
                    'details': response.text
                }, status=500)

            
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=500)
    else:
        return JsonResponse({'error': 'Invalid Method not allowed'}, status=405)
    

@csrf_exempt
def clear_chat(request):

    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            session_id = data.get('session_id')
            if session_id:
                ChatMessage.objects.filter(session_id=session_id).delete()
                return JsonResponse({'success': True})
            else:
                return JsonResponse({'error': 'No active session found'}, status=400)
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=500)

@csrf_exempt
def generate_image(request):
    """Generate image using Gemini 3.1 Flash Image Preview model"""
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            prompt = data.get('message', '').strip()
            session_id = data.get('session_id', str(uuid.uuid4()))
            
            if not prompt:
                return JsonResponse({'error': 'Prompt cannot be empty'}, status=400)
            
            # Limit prompt length
            if len(prompt) > 1000:
                prompt = prompt[:1000]
            
            # Save the prompt as a user message
            ChatMessage.objects.create(
                session_id=session_id,
                role='user',
                message=f"🎨 Generate image: {prompt}"
            )
            
            # Call OpenRouter API with Gemini model for image generation
            response = requests.post(
                url="https://openrouter.ai/api/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "http://localhost:8000",
                    "X-Title": "AI Assistant"
                },
                json={
                    "model": "black-forest-labs/flux.2-max",
                    "messages": [
                        {
                            "role": "user",
                            "content": f"Generate an image of: {prompt}"
                        }
                    ],
                    # "modalities": ["text", "image"],
                    "temperature": 1.0,
                    "max_tokens": 4096,
                }
            )
            
            if response.status_code == 200:
                ai_response = response.json()
                
                image_data = None
                text_description = ""
                
                # Parse the response
                if 'choices' in ai_response and len(ai_response['choices']) > 0:
                    message = ai_response['choices'][0].get('message', {})
                    
                    # Get text content if available
                    content = message.get('content', '')
                    if content and isinstance(content, str):
                        text_description = content
                    elif isinstance(content, list):
                        for part in content:
                            if isinstance(part, dict) and part.get('type') == 'text':
                                text_description += part.get('text', '')
                    
                    # Get image from message.images array (OpenRouter Gemini format)
                    images_list = message.get('images', [])
                    if images_list and len(images_list) > 0:
                        for img_item in images_list:
                            if isinstance(img_item, dict):
                                img_url_obj = img_item.get('image_url', {})
                                url = img_url_obj.get('url', '')
                                if url.startswith('data:'):
                                    # Extract base64 from data URI: "data:image/png;base64,XXXXX"
                                    if ',' in url:
                                        image_data = url.split(',', 1)[1]
                                    break
                
                # If we got image data, save it
                if image_data:
                    # Decode base64 image
                    image_bytes = base64.b64decode(image_data)
                    
                    # Save to database
                    generated_image = GenerateImage.objects.create(
                        session_id=session_id,
                        message=prompt
                    )
                    generated_image.image.save(
                        f'generated_{uuid.uuid4()}.png',
                        ContentFile(image_bytes),
                        save=True
                    )
                    
                    description = text_description.strip() if text_description.strip() else f"🖼️ Image generated for: {prompt}"
                    
                    # Save assistant response
                    ChatMessage.objects.create(
                        session_id=session_id,
                        role='assistant',
                        message=description
                    )
                    
                    return JsonResponse({
                        'success': True,
                        'message': description,
                        'image_url': generated_image.image.url,
                        'session_id': session_id
                    })
                else:
                    # No image data found
                    description = text_description.strip() if text_description.strip() else "The model did not return an image. Please try a different prompt."
                    
                    ChatMessage.objects.create(
                        session_id=session_id,
                        role='assistant',
                        message=description
                    )
                    
                    return JsonResponse({
                        'success': True,
                        'message': description,
                        'image_url': None,
                        'session_id': session_id
                    })
            else:
                error_message = f'API Error: {response.status_code}'
                error_details = response.text
                
                print(f"Image generation error: {error_message}")
                print(f"Response: {error_details}")
                
                ChatMessage.objects.create(
                    session_id=session_id,
                    role='assistant',
                    message=f"Unable to generate image. Error: {error_message}"
                )
                
                return JsonResponse({
                    'error': error_message,
                    'details': error_details
                }, status=500)
                
        except Exception as e:
            print(f"Exception in generate_image: {str(e)}")
            import traceback
            traceback.print_exc()
            
            return JsonResponse({'error': str(e)}, status=500)
    
    return JsonResponse({'error': 'Invalid request method'}, status=405)                
                    
