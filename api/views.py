from django.http import JsonResponse
from .models import Conversation, Message, Post
from .serializers import MessageSerializer
from django.shortcuts import get_object_or_404
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.models import User
from django.contrib.auth import authenticate
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view
from .models import UserProfile
import json
from django.utils import timezone
from .models import Post
from rest_framework.decorators import api_view, permission_classes 
from rest_framework.response import Response
from rest_framework import status, permissions
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated, AllowAny
from .serializers import PostSerializer
from django.utils.timezone import now
from .models import Conversation, Message 

@csrf_exempt
def register(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            username = data.get('username')
            email = data.get('email')
            password = data.get('password')

            if not username or not email or not password:
                return JsonResponse({'message': 'All fields are required'}, status=400)

            if User.objects.filter(username=username).exists():
                return JsonResponse({'message': 'Username already exists'}, status=400)

            user = User.objects.create_user(
                username=username,
                email=email,
                password=password
            )
            UserProfile.objects.create(user=user, avatar=username[0].upper())

            return JsonResponse({
                'success': True,
                'message': 'Signup successful',
                'user': {
                    'id': user.id,
                    'username': user.username,
                    'email': user.email
                }
            })

        except Exception as e:
            return JsonResponse({'message': str(e)}, status=500)

    return JsonResponse({'message': 'Invalid request method'}, status=405)

# GET all books
@api_view(['GET'])
@permission_classes([AllowAny])
def list_posts(request):
    posts = Post.objects.all().order_by('-id')  # newest first
    serializer = PostSerializer(posts, many=True)
    return Response(serializer.data)


@api_view(['POST'])
def login(request):
    email = request.data.get('email')
    password = request.data.get('password')

    try:
        user_obj = User.objects.get(email=email)
    except User.DoesNotExist:
        return Response(
            {'success': False, 'message': 'Invalid email or password'},
            status=status.HTTP_401_UNAUTHORIZED
        )

    user = authenticate(username=user_obj.username, password=password)

    if user is None:
        return Response(
            {'success': False, 'message': 'Invalid email or password'},
            status=status.HTTP_401_UNAUTHORIZED
        )

    token, _ = Token.objects.get_or_create(user=user)

    return Response({
        'success': True,
        'token': token.key,
        'user': {
            'id': user.id,
            'username': user.username,
            'email': user.email
        }
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def profile(request):
    profile = UserProfile.objects.get(user=request.user)
    return Response({
        "id": request.user.id,
        "username": request.user.username,
        "email": request.user.email,
        "avatar": profile.avatar,
        "last_seen": profile.last_seen
    })

# Update username
@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def update_profile(request):
    user = request.user
    username = request.data.get('username', None)
    if username:
        user.username = username
        user.save()
        return Response({'message': 'Username updated successfully'})
    return Response({'message': 'No username provided'}, status=400)

# Get all posts of logged-in user
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def my_posts(request):
    posts = Post.objects.filter(user=request.user).order_by('-created_at')
    serializer = PostSerializer(posts, many=True)
    return Response(serializer.data)

# Create new post
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def create_post(request):
    serializer = PostSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save(user=request.user)
        return Response({'success': True, 'message': 'Post created successfully'})
    return Response({'success': False, 'errors': serializer.errors}, status=400)

# Edit a post
@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def edit_post(request, post_id):
    try:
        post = Post.objects.get(id=post_id, user=request.user)
    except Post.DoesNotExist:
        return Response({'message': 'Post not found'}, status=404)

    serializer = PostSerializer(post, data=request.data, partial=True)  # <-- partial=True
    if serializer.is_valid():
        serializer.save()
        return Response({'message': 'Post updated successfully'})
    else:
        print(serializer.errors)  # debug: see why validation fails
        return Response({'errors': serializer.errors}, status=400)


# Delete a post
@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def delete_post(request, post_id):
    try:
        post = Post.objects.get(id=post_id, user=request.user)
    except Post.DoesNotExist:
        return Response({'message': 'Post not found'}, status=404)
    post.delete()
    return Response({'message': 'Post deleted successfully'})



@api_view(['POST'])
@permission_classes([IsAuthenticated])
def start_conversation(request):
    post_id = request.data.get("post_id")

    if not post_id:
        return Response({"error": "post_id missing"}, status=400)

    post = get_object_or_404(Post, book_id=post_id)

    # ❗ prevent chatting with self
    if post.user == request.user:
        return Response({"error": "You cannot chat with yourself"}, status=400)

    # ✅ check existing conversation
    conversation = Conversation.objects.filter(
        post=post,
        participants=request.user
    ).filter(
        participants=post.user
    ).first()

    # ✅ create if not exists
    if not conversation:
        conversation = Conversation.objects.create(post=post)
        conversation.participants.add(request.user, post.user)

    return Response({
        "conversation_id": conversation.id,
        "other_user": post.user.username  # 👈 ADD THIS
    })



@api_view(["POST"])
@permission_classes([IsAuthenticated])
def send_message(request):
    

    profile = UserProfile.objects.get(user=request.user)
    profile.last_seen = now()
    profile.save()

    conversation_id = request.data.get("conversation_id")
    content = request.data.get("content")

    if not conversation_id or not content:
        return Response({"error": "Missing data"}, status=400)

    conversation = get_object_or_404(
        Conversation,
        id=conversation_id
    )

    message = Message.objects.create(

        conversation=conversation,
        sender=request.user,
        content=content,
        is_read=False   # default single tick

    )

    return Response({

        "id": message.id,
        "content": message.content,
        "timestamp": message.timestamp,

        "sender_id": message.sender.id,   # ⭐ change key name
        "sender_username": message.sender.username,

        "is_read": message.is_read   # ⭐ ADD THIS

    })
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def get_messages(request, conversation_id):

    conversation = Conversation.objects.get(id=conversation_id)

    messages = Message.objects.filter(
    conversation=conversation,
    is_deleted=False
).order_by("timestamp")

    other_user = conversation.participants.exclude(
        id=request.user.id
    ).first()

    other_profile = UserProfile.objects.get(user=other_user)

    message_list = []

    for msg in messages:

        file_url = None

        if msg.file:
            file_url = request.build_absolute_uri(msg.file.url)

        message_list.append({

            "id": msg.id,

            "content": msg.content,

            "file_url": file_url,

            "timestamp": msg.timestamp,

            "sender_id": msg.sender.id,

            "sender_username": msg.sender.username,

            "is_read": msg.is_read

        })


    return Response({

        "messages": message_list,

        "other_user": other_user.username if other_user else "",

        "is_online": other_profile.is_online,

        "last_seen": other_profile.last_seen

    })
@api_view(['GET'])
@permission_classes([IsAuthenticated])

def chat_list(request):

    conversations = Conversation.objects.filter(
        participants=request.user
    ).order_by('-created_at')


    data = []

    for convo in conversations:

        other_user = convo.participants.exclude(
            id=request.user.id
        ).first()

        last_msg = Message.objects.filter(
            conversation=convo
        ).order_by('-timestamp').first()


        unread_count = Message.objects.filter(
            conversation=convo,
            is_read=False
        ).exclude(
            sender=request.user
        ).count()


        data.append({

            "conversation_id": convo.id,

            "username": other_user.username if other_user else "User",

            "last_message": last_msg.content if last_msg else "",

            "timestamp": last_msg.timestamp if last_msg else "",

            "unread_count": unread_count

        })


    return Response(data)




@api_view(['POST'])
@permission_classes([IsAuthenticated])
def send_file(request):
    conversation_id = request.data.get("conversation_id")
    file = request.FILES.get("file")

    conversation = Conversation.objects.get(id=conversation_id)

    msg = Message.objects.create(
        conversation=conversation,
        sender=request.user,
        file=file
    )

    file_url = request.build_absolute_uri(msg.file.url)

    return Response({
        "file_url": file_url,
        "sender_id": request.user.id,
        "sender_username": request.user.username,
        "timestamp": msg.timestamp.isoformat()
    })    
@api_view(['POST'])
def mark_read(request):

    conversation_id = request.data.get("conversation_id")

    Message.objects.filter(

        conversation_id=conversation_id,
        is_read=False

    ).exclude(

        sender=request.user

    ).update(is_read=True)

    return Response({"status":"read updated"})         
@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def delete_message(request, message_id):
    try:
        msg = Message.objects.get(id=message_id, sender=request.user)

        msg.is_deleted = True   # 👈 mark மட்டும்
        msg.save()

        return Response({"status": "deleted"})

    except Message.DoesNotExist:
        return Response({"error": "Message not found"}, status=404)