class DebugHeadersMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        print("--- DJANGO REQUEST DEBUG ---")
        print(f"Path: {request.path}")
        print(f"Method: {request.method}")
        print(f"Scheme: {request.scheme}")
        print(f"is_secure(): {request.is_secure()}")
        print(f"get_host(): {request.get_host()}")
        print(f"META HTTP_HOST: {request.META.get('HTTP_HOST')}")
        print(f"META HTTP_X_FORWARDED_HOST: {request.META.get('HTTP_X_FORWARDED_HOST')}")
        print(f"META HTTP_X_FORWARDED_PROTO: {request.META.get('HTTP_X_FORWARDED_PROTO')}")
        print(f"META HTTP_ORIGIN: {request.META.get('HTTP_ORIGIN')}")
        print(f"META HTTP_REFERER: {request.META.get('HTTP_REFERER')}")
        print("----------------------------")
        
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
                    print(f"Cleaned {header} from '{value}' to '{cleaned}'")
        
        # Also clean HTTP_X_FORWARDED_PROTO if it contains a comma-separated list
        if 'HTTP_X_FORWARDED_PROTO' in request.META:
            value = request.META['HTTP_X_FORWARDED_PROTO']
            if ',' in value:
                cleaned = value.split(',')[0].strip()
                request.META['HTTP_X_FORWARDED_PROTO'] = cleaned
                print(f"Cleaned HTTP_X_FORWARDED_PROTO from '{value}' to '{cleaned}'")
        
        return self.get_response(request)
