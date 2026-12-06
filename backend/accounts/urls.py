from django.urls import path
from .views import LogoutView, RegisterView, LoginView, CurrentUserView, ProfileView, ProfileAvatarUploadView
from .public_views import PublicProfileView

urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("login/", LoginView.as_view(), name="login"),
    path("me/", CurrentUserView.as_view(), name="current-user"),
    path("profile/", ProfileView.as_view(), name="profile"),
    path("profile/avatar/", ProfileAvatarUploadView.as_view(), name="profile-avatar"),
    path("profiles/<int:user_id>/", PublicProfileView.as_view(), name="public-profile"),
    path("logout/", LogoutView.as_view(), name="logout"),
]
