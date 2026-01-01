from flask import Flask, request, Response, jsonify, send_file
from flask_cors import CORS
import requests
from io import BytesIO
import os
from dotenv import load_dotenv
import logging

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
CORS(app)  # Enable CORS for all routes

# Configuration
API_KEY = os.getenv('API_KEY', 'CODEX_OUTFIT')
SOURCE_URL = os.getenv('SOURCE_URL', 'http://danger-info-alpha.vercel.app/outfit-image')
CACHE_DURATION = int(os.getenv('CACHE_DURATION', '3600'))

@app.route('/')
def home():
    """API Documentation"""
    return jsonify({
        'api': 'CODEX Outfit Image API',
        'version': '1.0.0',
        'endpoints': {
            '/outfit': 'GET - Get outfit image (requires uid and key parameters)',
            '/health': 'GET - Health check endpoint'
        },
        'parameters': {
            'uid': 'User ID (required)',
            'key': f'API key (must be: {API_KEY})'
        },
        'example': f'https://{request.host}/outfit?uid=12345&key={API_KEY}'
    })

@app.route('/health')
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'timestamp': get_current_timestamp()
    })

@app.route('/outfit', methods=['GET'])
def get_outfit():
    """
    Get outfit image from source
    
    Query Parameters:
    - uid: User ID (required)
    - key: API key (required, must be CODEX_OUTFIT)
    
    Returns: Image data as GIF/PNG/JPEG
    """
    try:
        # Get query parameters
        uid = request.args.get('uid')
        api_key = request.args.get('key')
        
        logger.info(f"Request received - UID: {uid}, Key provided: {bool(api_key)}")
        
        # Validate API key
        if not api_key:
            logger.warning("Missing API key")
            return jsonify({
                'error': True,
                'message': 'API key is required',
                'code': 'MISSING_API_KEY'
            }), 401
        
        if api_key != API_KEY:
            logger.warning(f"Invalid API key: {api_key}")
            return jsonify({
                'error': True,
                'message': 'Invalid API key',
                'code': 'INVALID_API_KEY'
            }), 401
        
        # Validate UID
        if not uid:
            logger.warning("Missing UID")
            return jsonify({
                'error': True,
                'message': 'UID parameter is required',
                'code': 'MISSING_UID'
            }), 400
        
        # Check if UID is valid format (basic validation)
        if not uid.isalnum():
            return jsonify({
                'error': True,
                'message': 'Invalid UID format',
                'code': 'INVALID_UID_FORMAT'
            }), 400
        
        # Prepare request to source
        source_params = {
            'uid': uid,
            'key': 'DANGER-OUTFIT'  # Original source key
        }
        
        headers = {
            'User-Agent': 'CODEX-OUTFIT-API/1.0',
            'Accept': 'image/*',
            'X-Forwarded-For': request.remote_addr or 'unknown'
        }
        
        logger.info(f"Fetching from source: {SOURCE_URL} with UID: {uid}")
        
        # Make request to source with timeout
        try:
            response = requests.get(
                SOURCE_URL,
                params=source_params,
                headers=headers,
                timeout=30,  # 30 second timeout
                stream=True  # Stream response for large images
            )
            
            response.raise_for_status()
            
        except requests.exceptions.Timeout:
            logger.error("Request to source timed out")
            return jsonify({
                'error': True,
                'message': 'Source request timed out',
                'code': 'SOURCE_TIMEOUT'
            }), 504
            
        except requests.exceptions.ConnectionError:
            logger.error("Cannot connect to source")
            return jsonify({
                'error': True,
                'message': 'Cannot connect to source server',
                'code': 'SOURCE_CONNECTION_ERROR'
            }), 502
            
        except requests.exceptions.HTTPError as e:
            logger.error(f"Source returned error: {e.response.status_code}")
            return jsonify({
                'error': True,
                'message': f'Source returned error: {e.response.status_code}',
                'code': 'SOURCE_ERROR',
                'source_status': e.response.status_code
            }), 502
        
        # Get content type from source
        content_type = response.headers.get('Content-Type', 'image/gif')
        
        # Check if it's actually an image
        if not content_type.startswith('image/'):
            logger.warning(f"Source returned non-image content: {content_type}")
            return jsonify({
                'error': True,
                'message': 'Source did not return an image',
                'content_type': content_type,
                'code': 'NON_IMAGE_RESPONSE'
            }), 502
        
        # Get image data
        image_data = response.content
        
        # Validate image data
        if not image_data or len(image_data) == 0:
            logger.warning("Empty image data received from source")
            return jsonify({
                'error': True,
                'message': 'Empty image received from source',
                'code': 'EMPTY_IMAGE'
            }), 502
        
        logger.info(f"Successfully fetched image - Size: {len(image_data)} bytes, Type: {content_type}")
        
        # Create response with image data
        flask_response = Response(
            image_data,
            status=200,
            content_type=content_type,
            headers={
                'Cache-Control': f'public, max-age={CACHE_DURATION}, s-maxage={CACHE_DURATION}',
                'Access-Control-Allow-Origin': '*',
                'Access-Control-Expose-Headers': 'Content-Type, Content-Length, X-API-Version',
                'X-API-Source': 'danger-info-alpha.vercel.app',
                'X-API-Version': '1.0.0',
                'X-Request-ID': uid
            }
        )
        
        return flask_response
        
    except Exception as e:
        logger.error(f"Unexpected error: {str(e)}", exc_info=True)
        return jsonify({
            'error': True,
            'message': 'Internal server error',
            'code': 'INTERNAL_ERROR',
            'details': str(e) if app.debug else None
        }), 500

@app.route('/outfit', methods=['OPTIONS'])
def options_outfit():
    """Handle CORS preflight requests"""
    response = Response()
    response.headers.add('Access-Control-Allow-Origin', '*')
    response.headers.add('Access-Control-Allow-Methods', 'GET, OPTIONS')
    response.headers.add('Access-Control-Allow-Headers', 
                        'Content-Type, Authorization, X-Requested-With')
    response.headers.add('Access-Control-Max-Age', '86400')
    return response

@app.route('/outfit-info', methods=['GET'])
def outfit_info():
    """Get information about the outfit API"""
    return jsonify({
        'api_name': 'CODEX Outfit Image API',
        'description': 'Proxy service for outfit images',
        'source': SOURCE_URL,
        'api_key_required': True,
        'rate_limit': 'None',
        'cache_duration': f'{CACHE_DURATION} seconds',
        'supported_formats': ['gif', 'png', 'jpeg', 'jpg', 'webp'],
        'contact': 'Add your contact info here'
    })

# Error handlers
@app.errorhandler(404)
def not_found(error):
    return jsonify({
        'error': True,
        'message': 'Endpoint not found',
        'code': 'NOT_FOUND'
    }), 404

@app.errorhandler(405)
def method_not_allowed(error):
    return jsonify({
        'error': True,
        'message': 'Method not allowed',
        'code': 'METHOD_NOT_ALLOWED'
    }), 405

def get_current_timestamp():
    """Get current timestamp in ISO format"""
    from datetime import datetime
    return datetime.utcnow().isoformat() + 'Z'

if __name__ == '__main__':
    port = int(os.getenv('PORT', 3000))
    debug = os.getenv('FLASK_ENV') == 'development'
    
    logger.info(f"Starting CODEX Outfit API on port {port}")
    logger.info(f"API Key: {API_KEY}")
    logger.info(f"Source URL: {SOURCE_URL}")
    
    app.run(host='0.0.0.0', port=port, debug=debug)