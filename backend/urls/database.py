from django.urls import path

from handlers.database import (
    handle_database_model,
    handle_database_model_row,
    handle_database_models,
)

urlpatterns = [
    path('models', handle_database_models, name='admin-database-models'),
    path('models/<str:model_key>', handle_database_model, name='admin-database-model'),
    path('models/<str:model_key>/<int:pk>', handle_database_model_row, name='admin-database-model-row'),
]
