# Dockerfile to create the container for the
# modeler of project PEW (Price Exuberance Warning)
FROM python:3.11-slim 
ENV PYTHONDONTWRITEBYTECODE=1 
ENV PYTHONUNBUFFERED=1
WORKDIR /app 
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY pew_functions.py pew_models.py pew_modeler.py ./
CMD ["python", "pew_modeler.py"] 
