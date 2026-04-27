from flask import Flask
from flask_cors import CORS

from core.middleware.leaf_context import storage_context_middleware
from routes import register_routes

def create_app():
    app = Flask(__name__)
    CORS(app)

    app.before_request(storage_context_middleware)
    register_routes(app)
    
    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=True)