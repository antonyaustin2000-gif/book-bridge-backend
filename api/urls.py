from django.urls import path
from . import views
from .views import register, login, create_post, list_posts, my_posts, edit_post, delete_post, profile, update_profile
from .views import start_conversation, send_message, get_messages, chat_list, send_file, delete_message


urlpatterns = [
    path('register/', views.register),
    path('login/', views.login),
    path('posts/', create_post),
    path('posts/all/', list_posts),
    path('posts/my/', my_posts),
    path('profile/', profile),
    path('profile/update/', update_profile),
    
    path('posts/edit/<int:post_id>/', edit_post),
    path('posts/delete/<int:post_id>/', delete_post),
    path("start-conversation/", start_conversation),
    path("send-message/", send_message),
    path("messages/<int:conversation_id>/", get_messages),
    path('chat-list/', chat_list),
    path('mark-read/', views.mark_read),
    path('send-file/', send_file),
    path('delete-message/<int:message_id>', delete_message),
    

]


