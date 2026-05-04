from flask import Blueprint
from .dataset_routes import dataset_bp
from .storage_routes import storage_bp
from .export_routes import export_bp
from .retraining_routes import training_bp
from .test_routes import test_bp

# routes package
def register_routes(app):    
    app.register_blueprint(dataset_bp)
    app.register_blueprint(storage_bp)
    app.register_blueprint(export_bp)
    app.register_blueprint(training_bp)
    app.register_blueprint(test_bp)
