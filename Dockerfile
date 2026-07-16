FROM python:3.12-slim
WORKDIR /app
COPY . /app
RUN pip install --no-cache-dir -r requirements.txt
EXPOSE 7860
CMD ["sh", "-c", "python manage.py migrate editor 0001 --fake && python manage.py migrate && python manage.py runserver 0.0.0.0:7860"]