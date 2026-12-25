from django.utils.cache import add_never_cache_headers

def no_cache(get_response):
    def respond(request):
        response = get_response(request)
        add_never_cache_headers(response)
        return response
    return respond
