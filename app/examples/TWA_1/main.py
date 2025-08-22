from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from app.api.endpoints import webapp
# ...existing imports...

app = FastAPI()

# ...existing code...

# Montar archivos estáticos
app.mount("/static", StaticFiles(directory="app/static"), name="static")

# Incluir router de webapp
app.include_router(webapp.router, prefix="/webapp", tags=["webapp"])

# ...existing code...