from django.db import models
from django.contrib.auth.models import User
import json

class Homograph(models.Model):
    id = models.AutoField(primary_key=True)
    word = models.CharField(max_length=255)
    gram_style = models.TextField(blank=True, null=True)
    extra_text = models.TextField(blank=True, null=True)
    comment = models.TextField(blank=True, null=True)
    definition = models.TextField(blank=True, null=True)
    word_unstressed = models.CharField(max_length=255, blank=True, null=True)
    last_edited = models.DateTimeField(auto_now=True)
    priority = models.IntegerField(
        choices=[
            (0, 'видалити'),
            (1, '1'),
            (2, '2'),
            (3, '3'),
        ],
        blank=True,
        null=True,
        default=None
    )
    assigned_to = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_homographs',
        db_column='assigned_to_id'
    )


    class Meta:
        db_table = 'homographs'

    @property
    def default_definition(self):
        d = None
        if self.definition:
            try:
                d = json.loads(self.definition)
            except json.JSONDecodeError:
                return self.definition

        definition_str = self.gram_style.strip() if self.gram_style else ''
        
        extra = self.extra_text.strip() if self.extra_text else ''
        if extra:
            definition_str += ', ' + extra
            
        comm = self.comment.strip() if self.comment else ''
        if comm:
            definition_str += ', ' + comm
            
        if definition_str and isinstance(d, list) and d:
            definition_str += '. \n' + '\n'.join(d)
        elif isinstance(d, list) and d:
            definition_str = '\n'.join(d)
            
        return definition_str

    def __str__(self):
        return self.word

class SkippedHomograph(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='skipped_homographs')
    homograph = models.ForeignKey(Homograph, on_delete=models.CASCADE, related_name='skipped_by_users')

    class Meta:
        db_table = 'skipped_homographs'
        unique_together = ('user', 'homograph')




