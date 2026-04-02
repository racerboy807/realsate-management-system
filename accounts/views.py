from django.shortcuts import render, redirect
from django.contrib.auth import login, logout, authenticate
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from .forms import UserLoginForm, AgentLoginForm, UserRegisterForm
from .models import CustomUser


def _save_login_activity(request, user, role):
    try:
        from plots.models import LoginActivity
        LoginActivity.objects.create(
            user=user,
            ip_address=request.META.get('REMOTE_ADDR', ''),
            user_agent=request.META.get('HTTP_USER_AGENT', '')[:300],
            role=role,
        )
    except Exception:
        pass


def login_choice(request):
    if request.user.is_authenticated:
        return redirect('plots:sitemap')
    return render(request, 'accounts/login_choice.html')


def user_login(request):
    if request.user.is_authenticated:
        return redirect('plots:sitemap')
    form = UserLoginForm(request, data=request.POST or None)
    if request.method == 'POST':
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            _save_login_activity(request, user, 'client')
            messages.success(request, f'Welcome back, {user.username}!')
            return redirect('plots:sitemap')
        messages.error(request, 'Invalid credentials.')
    return render(request, 'accounts/user_login.html', {'form': form})


def agent_login(request):
    if request.user.is_authenticated:
        return redirect('plots:sitemap')
    form = AgentLoginForm(request, data=request.POST or None)
    if request.method == 'POST':
        if form.is_valid():
            user = form.get_user()
            if user.role != 'agent' and not user.is_superuser:
                messages.error(request, 'Access denied. Agent credentials only.')
                return redirect('accounts:agent_login')
            login(request, user)
            role = 'admin' if user.is_superuser else 'agent'
            _save_login_activity(request, user, role)
            messages.success(request, f'Welcome Agent {user.username}!')
            return redirect('plots:sitemap')
        messages.error(request, 'Invalid agent credentials.')
    return render(request, 'accounts/agent_login.html', {'form': form})


def user_register(request):
    form = UserRegisterForm(request.POST or None)
    if request.method == 'POST':
        if form.is_valid():
            user = form.save(commit=False)
            user.role = 'user'
            user.save()
            login(request, user)
            _save_login_activity(request, user, 'client')
            messages.success(request, 'Account created successfully!')
            return redirect('plots:sitemap')
    return render(request, 'accounts/register.html', {'form': form})


def user_logout(request):
    logout(request)
    messages.info(request, 'You have been logged out.')
    return redirect('accounts:login_choice')