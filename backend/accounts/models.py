import logging

from django.db import models
from django.contrib.auth.models import User
from pgvector.django import VectorField
from django.db.models.signals import post_save
from django.dispatch import receiver


class Profile(models.Model):
    user = models.OneToOneField(User,on_delete=models.CASCADE,related_name="profile")

    full_name = models.CharField(max_length=100,blank=True,default="")
    username = models.CharField(max_length=100,unique=True,null=True,blank=True)
    phone= models.CharField(max_length=15,unique=True,null=True,blank=True)

    city = models.CharField(max_length=50,blank=True,default="")
    state = models.CharField(max_length=50,blank=True,default="")

    bio = models.TextField(blank=True,default="")

    class Occupation(models.TextChoices):
        CITIZEN = "citizen", "Citizen"
        STUDENT = "student", "Student"
        GOVERNMENT_OFFICIAL = "government_official", "Government Official"
        PRIVATE_SECTOR = "private_sector", "Private Sector"
        SELF_EMPLOYED = "self_employed", "Self-employed"
        OTHER = "other", "Other"

    occupation = models.CharField(
        max_length=30,
        choices=Occupation.choices,
        default=Occupation.CITIZEN,
    )

    avatar_path = models.CharField(
    max_length=500,
    blank=True,
    default="",
    )

    # official = Suggested Solution Room ka "Admin Only" panel dekh aur badal sakta hai.
    # Ye sirf Django admin se badla jata hai (API se nahi, taaki koi khud official na ban sake)
    class Role(models.TextChoices):
        CITIZEN = "citizen", "Citizen"
        OFFICIAL = "official", "Government / Official"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.CITIZEN)

    # Bind the immutable Supabase subject, not just an email address.
    supabase_uid = models.UUIDField(null=True, blank=True, unique=True, editable=False)

    embedding = VectorField(dimensions=384, null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.username or self.user.username

@receiver(post_save, sender=Profile)
def update_profile_embedding(sender, instance, created, update_fields, **kwargs):
    # avatar upload ya embedding-only save pe dobara embedding mat banao
    if update_fields is not None and not (
        {"username", "full_name"} & set(update_fields)
    ):
        return

    text = f"{instance.username or ''} {instance.full_name or ''}".strip()
    if not text:
        return

    try:
        from .utils import get_embedding

        Profile.objects.filter(pk=instance.pk).update(
            embedding=get_embedding(text)
        )
    except Exception:
        logging.getLogger(__name__).exception("Embedding generation failed")

class RevokedJWT(models.Model):
    """Stores revoked first-party access JWT IDs until their natural expiry."""

    jti = models.CharField(max_length=36, unique=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="revoked_jwts")
    expires_at = models.DateTimeField(db_index=True)
    revoked_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["expires_at"], name="accounts_re_expires_9f0a4b_idx")]
