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
                    print(f"Cleaned {header} from '{value}' to '{cleaned}'", flush=True)
        
        # If the request came via HTTPS (indicated by Origin or Referer) but X-Forwarded-Proto is missing,
        # force HTTP_X_FORWARDED_PROTO to 'https' so Django knows the connection is secure.
        origin = request.META.get('HTTP_ORIGIN', '')
        referer = request.META.get('HTTP_REFERER', '')
        is_https = origin.startswith('https://') or referer.startswith('https://')
        
        proto = request.META.get('HTTP_X_FORWARDED_PROTO')
        if not proto and is_https:
            request.META['HTTP_X_FORWARDED_PROTO'] = 'https'
            print("Forced HTTP_X_FORWARDED_PROTO to 'https' based on Origin/Referer", flush=True)
        elif proto and ',' in proto:
            cleaned = proto.split(',')[0].strip()
            request.META['HTTP_X_FORWARDED_PROTO'] = cleaned
            print(f"Cleaned HTTP_X_FORWARDED_PROTO from '{proto}' to '{cleaned}'", flush=True)
        
        return self.get_response(request)
