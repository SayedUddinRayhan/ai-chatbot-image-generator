from django.db import models

# Create your models here.


class ChatMessage(models.Model):
    ROLE_CHOICES = [
        ('user', 'User'),
        ('assistant', 'Assistant'),
    ]
    
    session_id = models.CharField(max_length=100, db_index=True)
    role = models.CharField(max_length=10, choices=ROLE_CHOICES)
    message = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['timestamp']

    def __str__(self):
        return f'{self.role}: {self.message[:50]}...' 


class GenerateImage(models.Model):
    session_id= models.CharField(max_length=100, db_index=True)
    image= models.ImageField(upload_to='generated_images/')
    message= models.TextField()
    timestamp= models.DateTimeField(auto_now_add=True)