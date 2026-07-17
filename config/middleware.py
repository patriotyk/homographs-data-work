class DebugHeadersMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        print("--- DJANGO REQUEST DEBUG ---", flush=True)
        print(f"Path: {request.path}", flush=True)
        print(f"Method: {request.method}", flush=True)
        print(f"Scheme: {request.scheme}", flush=True)
        print(f"is_secure(): {request.is_secure()}", flush=True)
        print(f"get_host(): {request.get_host()}", flush=True)
        print(f"META HTTP_HOST: {request.META.get('HTTP_HOST')}", flush=True)
        print(f"META HTTP_X_FORWARDED_HOST: {request.META.get('HTTP_X_FORWARDED_HOST')}", flush=True)
        print(f"META HTTP_X_FORWARDED_PROTO: {request.META.get('HTTP_X_FORWARDED_PROTO')}", flush=True)
        print(f"META HTTP_ORIGIN: {request.META.get('HTTP_ORIGIN')}", flush=True)
        print(f"META HTTP_REFERER: {request.META.get('HTTP_REFERER')}", flush=True)
        print(f"COOKIES: {request.COOKIES}", flush=True)
        
        # Step-by-step Django CSRF validation check
        try:
            from django.conf import settings
            from django.middleware.csrf import _check_token_format, _unmask_cipher_token, CSRF_TOKEN_LENGTH
            cookie_val = request.COOKIES.get(settings.CSRF_COOKIE_NAME)
            print(f"DEBUG CSRF COOKIE VAL: {cookie_val}", flush=True)
            if cookie_val:
                try:
                    _check_token_format(cookie_val)
                    print("DEBUG CSRF FORMAT CHECK: PASSED", flush=True)
                    if len(cookie_val) == CSRF_TOKEN_LENGTH:
                        secret = _unmask_cipher_token(cookie_val)
                    else:
                        secret = cookie_val
                    print(f"DEBUG CSRF SECRET: {secret}", flush=True)
                except Exception as e:
                    print(f"DEBUG CSRF FORMAT CHECK FAILED: {type(e).__name__}: {e}", flush=True)
            else:
                print("DEBUG CSRF COOKIE: NOT FOUND IN COOKIES", flush=True)
        except Exception as e:
            print(f"DEBUG CSRF IMPORT/SETUP ERROR: {type(e).__name__}: {e}", flush=True)
            
        print("----------------------------", flush=True)
        
        response = self.get_response(request)
        return response


class FixForwardedHostMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Hugging Face Spaces proxy might send a comma-separated list in X-Forwarded-Host or Host
        for header in ['HTTP_X_FORWARDED_HOST', 'HTTP_HOST']:
            if header in request.META:
                value = request.META[header]
                if ',' in value:
                    # Clean it by taking the first host in the list (or last, let's log and see, but usually the first one is the client host)
                    cleaned = value.split(',')[0].strip()
                    request.META[header] = cleaned
        
        # Fix comma-separated cookies in HTTP_COOKIE header (e.g., Cloudflare/HF proxy joining with commas)
        if 'HTTP_COOKIE' in request.META:
            cookie_str = request.META['HTTP_COOKIE']
            import re
            cleaned_cookie_str = re.sub(r',\s*([a-zA-Z0-9_\-]+)=', r'; \1=', cookie_str)
            if cleaned_cookie_str != cookie_str:
                request.META['HTTP_COOKIE'] = cleaned_cookie_str
                print(f"Cleaned HTTP_COOKIE header to format it properly", flush=True)
                if hasattr(request, '_cookies'):
                    delattr(request, '_cookies')
        # If running on Hugging Face Spaces, force HTTPS scheme because all external traffic is HTTPS.
        import os
        if os.environ.get('SPACE_HOST'):
            request.META['HTTP_X_FORWARDED_PROTO'] = 'https'
        
        # Clean HTTP_X_FORWARDED_PROTO if it contains a comma-separated list
        proto = request.META.get('HTTP_X_FORWARDED_PROTO')
        if proto and ',' in proto:
            cleaned = proto.split(',')[0].strip()
            request.META['HTTP_X_FORWARDED_PROTO'] = cleaned
            print(f"Cleaned HTTP_X_FORWARDED_PROTO from '{proto}' to '{cleaned}'", flush=True)
        
        return self.get_response(request)
