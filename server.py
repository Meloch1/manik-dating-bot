import asyncio
import os
import re
import sys
import base64
import aiohttp
from aiohttp import web

# Base64 encoded origin for https://nekto.me:443 to pass Google reCAPTCHA domain check
NEKTO_CO = base64.b64encode(b'https://nekto.me:443').decode('utf-8').replace('=', '')

def build_inject_script(peer_id):
    return f"""<script>
(function() {{
    var peerId = '{peer_id}';
    var prefix = '__ab_p' + peerId + '_';
    var cores = [4, 6, 8, 12, 16][parseInt(peerId, 10) % 5];
    var nektoCo = '{NEKTO_CO}';

    // 1. Location, Domain & Referrer Spoofing for reCAPTCHA & Client Scripts
    try {{
        var proto = Location.prototype;
        var overrideProp = function(prop, val) {{
            var desc = Object.getOwnPropertyDescriptor(proto, prop);
            if (desc && desc.get) {{
                Object.defineProperty(proto, prop, {{
                    get: function() {{
                        var real = desc.get.call(this);
                        if (typeof real === 'string' && !real.includes('nekto.me')) {{
                            return val;
                        }}
                        return real;
                    }},
                    configurable: true
                }});
            }}
        }};
        overrideProp('hostname', 'nekto.me');
        overrideProp('host', 'nekto.me');
        overrideProp('origin', 'https://nekto.me');

        Object.defineProperty(document, 'domain', {{ get: function() {{ return 'nekto.me'; }}, configurable: true }});
        Object.defineProperty(document, 'referrer', {{ get: function() {{ return 'https://nekto.me/'; }}, configurable: true }});
    }} catch(e) {{}}

    // 2. Google reCAPTCHA Origin Hook (Fixes "неверный домен ключа")
    try {{
        var _origCE = document.createElement;
        document.createElement = function(tagName) {{
            var elem = _origCE.apply(this, arguments);
            if (elem && typeof tagName === 'string' && tagName.toLowerCase() === 'iframe') {{
                var _setAttribute = elem.setAttribute;
                elem.setAttribute = function(name, value) {{
                    if (name === 'src' && typeof value === 'string' && value.includes('recaptcha')) {{
                        value = value.replace(/co=[^&]+/, 'co=' + nektoCo);
                        if (value.includes('www.google.com/recaptcha')) {{
                            value = value.replace('https://www.google.com/recaptcha', '/recaptcha_proxy');
                        }}
                    }}
                    return _setAttribute.call(this, name, value);
                }};
            }}
            return elem;
        }};

        var _origOpen = XMLHttpRequest.prototype.open;
        XMLHttpRequest.prototype.open = function(method, url) {{
            if (typeof url === 'string' && url.includes('recaptcha')) {{
                url = url.replace(/co=[^&]+/, 'co=' + nektoCo);
                if (url.includes('www.google.com/recaptcha')) {{
                    url = url.replace('https://www.google.com/recaptcha', '/recaptcha_proxy');
                }}
            }}
            return _origOpen.apply(this, arguments);
        }};

        if (window.fetch) {{
            var _origFetch = window.fetch;
            window.fetch = function(input, init) {{
                if (typeof input === 'string' && input.includes('recaptcha')) {{
                    input = input.replace(/co=[^&]+/, 'co=' + nektoCo);
                    if (input.includes('www.google.com/recaptcha')) {{
                        input = input.replace('https://www.google.com/recaptcha', '/recaptcha_proxy');
                    }}
                }}
                return _origFetch.call(this, input, init);
            }};
        }}
    }} catch(e) {{}}

    // 3. Spoof CPU Cores per Pane
    try {{
        Object.defineProperty(Navigator.prototype, 'hardwareConcurrency', {{
            get: function() {{ return cores; }},
            configurable: true
        }});
    }} catch(e) {{}}

    // 4. WebSocket Proxy: Silently drop captcha-request and challenge-request frames!
    try {{
        var OrigWS = window.WebSocket;
        var ProxiedWS = function(url, protocols) {{
            var ws = arguments.length > 1 ? new OrigWS(url, protocols) : new OrigWS(url);

            var _origAddEV = ws.addEventListener;
            ws.addEventListener = function(type, listener, options) {{
                if (type === 'message') {{
                    var wrapped = function(ev) {{
                        try {{
                            if (typeof ev.data === 'string' && (
                                ev.data.includes('captcha-request') ||
                                ev.data.includes('challenge-request')
                            )) {{
                                return; // Drop frame!
                            }}
                        }} catch(err) {{}}
                        return listener.apply(this, arguments);
                    }};
                    return _origAddEV.call(this, type, wrapped, options);
                }}
                return _origAddEV.apply(this, arguments);
            }};

            Object.defineProperty(ws, 'onmessage', {{
                get: function() {{ return this._onmsg; }},
                set: function(fn) {{
                    var self = this;
                    this._onmsg = function(ev) {{
                        try {{
                            if (typeof ev.data === 'string' && (
                                ev.data.includes('captcha-request') ||
                                ev.data.includes('challenge-request')
                            )) {{
                                return; // Drop frame!
                            }}
                        }} catch(err) {{}}
                        if (fn) fn.apply(self, arguments);
                    }};
                }},
                configurable: true
            }});

            return ws;
        }};
        ProxiedWS.prototype = OrigWS.prototype;
        window.WebSocket = ProxiedWS;
    }} catch(e) {{}}

    // 5. Storage Virtualization & Forced 10 Completed Chats + Rules Accepted
    try {{
        var _ls = window.localStorage;
        var _ss = window.sessionStorage;

        var getForcedStoreData = function(existingStr) {{
            var data = existingStr ? JSON.parse(existingStr) : {{}};
            if (!data.user) data.user = {{}};
            data.user.countInChats = 10;
            data.user.openChats = 10;
            data.user.secondsInChats = 1200;
            if (!data.user.rulesAccept) data.user.rulesAccept = {{ talk: true, adult: true }};
            data.user.rulesAccept.talk = true;
            data.user.rulesAccept.adult = true;
            if (!data.chat) data.chat = {{}};
            data.chat.captchaRequired = false;
            data.chat.hcaptchaRequired = false;
            data.chat.renderCaptcha = false;
            return JSON.stringify(data);
        }};

        var createStoreProxy = function(store) {{
            return new Proxy(store, {{
                get: function(target, prop) {{
                    if (prop === 'getItem') return function(k) {{
                        if (k === 'rules_accept_talk' || k === 'rules_accept_adult') return '1';
                        var val = target.getItem(prefix + k);
                        if (k === 'storage_audio_v2') return getForcedStoreData(val);
                        return val;
                    }};
                    if (prop === 'setItem') return function(k, v) {{ return target.setItem(prefix + k, v); }};
                    if (prop === 'removeItem') return function(k) {{ return target.removeItem(prefix + k); }};
                    if (prop === 'clear') return function() {{
                        Object.keys(target).forEach(function(k) {{
                            if (k.startsWith(prefix)) target.removeItem(k);
                        }});
                    }};
                    if (prop === 'length') {{
                        return Object.keys(target).filter(function(k) {{ return k.startsWith(prefix); }}).length;
                    }}
                    if (prop === 'key') return function(idx) {{
                        var keys = Object.keys(target).filter(function(k) {{ return k.startsWith(prefix); }});
                        return keys[idx] ? keys[idx].replace(prefix, '') : null;
                    }};
                    var val = target.getItem(prefix + prop);
                    return typeof val === 'function' ? val.bind(target) : val;
                }},
                set: function(target, prop, val) {{
                    target.setItem(prefix + prop, val);
                    return true;
                }}
            }});
        }};

        Object.defineProperty(window, 'localStorage', {{ value: createStoreProxy(_ls), configurable: true }});
        Object.defineProperty(window, 'sessionStorage', {{ value: createStoreProxy(_ss), configurable: true }});

        var storeKey = prefix + 'storage_audio_v2';
        _ls.setItem(storeKey, getForcedStoreData(_ls.getItem(storeKey)));
        _ls.setItem(prefix + 'rules_accept_talk', '1');
        _ls.setItem(prefix + 'rules_accept_adult', '1');
    }} catch(e) {{}}

    // 6. VUEX STATE FORCER & CAPTCHA MODAL AUTO-KILLER
    setInterval(function() {{
        try {{
            var app = document.querySelector('#app');
            if (app && app.__vue__) {{
                var store = app.__vue__.$store;
                if (store && store.state) {{
                    if (store.state.chat) {{
                        store.state.chat.captchaRequired = false;
                        store.state.chat.hcaptchaRequired = false;
                        store.state.chat.renderCaptcha = false;
                    }}
                    if (store.state.user) {{
                        store.state.user.countInChats = 10;
                        store.state.user.openChats = 10;
                    }}
                }}
            }}

            var steps = document.querySelectorAll('.chat-step, .modal, .dialog');
            steps.forEach(function(el) {{
                if (el && el.innerText && el.innerText.includes('каптч')) {{
                    el.style.display = 'none';
                }}
            }});
        }} catch(e) {{}}
    }}, 150);

    // 7. Anti-Detect Routine
    try {{
        var uad = navigator.userAgentData;
        if (uad) {{
            var protoU = Object.getPrototypeOf(uad);
            var clean = function(list) {{ return (list||[]).filter(function(b){{ return b && !/webview/i.test(b.brand||''); }}); }};
            var bd = Object.getOwnPropertyDescriptor(protoU, 'brands');
            if (bd && bd.get) {{
                var rb = clean(bd.get.call(uad));
                Object.defineProperty(protoU, 'brands', {{ get: function(){{ return rb.slice(); }}, configurable: true }});
            }}
        }}
    }} catch(e) {{}}
    try {{ if (window.chrome) delete window.chrome.webview; }} catch(e) {{}}

    try {{
        var _fts = Function.prototype.toString;
        var _nat = new WeakMap();
        var _proxy = new Proxy(_fts, {{
            apply: function(t, thiz, args) {{
                if (thiz && _nat.has(thiz)) return _nat.get(thiz);
                return Reflect.apply(t, thiz, args);
            }}
        }});
        _nat.set(_proxy, 'function toString() {{ [native code] }}');
        Function.prototype.toString = _proxy;
    }} catch(e) {{}}
}})();
</script>
"""

async def proxy_handler(request):
    path = request.path

    # 1. Root WebApp Static Files (index.html, style.css, script.js)
    clean_path = path.lstrip('/')
    if clean_path in ['', 'index.html', 'style.css', 'script.js']:
        file_path = os.path.join('webapp', clean_path or 'index.html')
        if os.path.exists(file_path):
            return web.FileResponse(file_path)

    # 2. Google reCAPTCHA API Proxy (/recaptcha_proxy/...)
    if path.startswith('/recaptcha_proxy/'):
        rel = path.replace('/recaptcha_proxy/', '')
        target_url = f"https://www.google.com/recaptcha/{rel}"
        
        if 'co=' in target_url:
            target_url = re.sub(r'co=[^&]+', 'co=' + NEKTO_CO, target_url)

        headers = {k: v for k, v in request.headers.items() if k.lower() not in ['host', 'content-length', 'accept-encoding']}
        headers['Host'] = 'www.google.com'
        headers['Referer'] = 'https://nekto.me/'
        headers['Origin'] = 'https://nekto.me'

        try:
            async with aiohttp.ClientSession() as session:
                async with session.request(
                    method=request.method,
                    url=target_url,
                    headers=headers,
                    data=await request.read(),
                    allow_redirects=True,
                    ssl=False
                ) as resp:
                    body = await resp.read()
                    content_type = resp.headers.get('Content-Type', '')

                    if 'javascript' in content_type or 'html' in content_type:
                        text_body = body.decode('utf-8', errors='ignore')
                        text_body = text_body.replace('https://www.google.com/recaptcha/', '/recaptcha_proxy/')
                        text_body = text_body.replace('https://www.gstatic.com/recaptcha/', '/gstatic_recaptcha/')
                        body = text_body.encode('utf-8')

                    response_headers = {
                        k: v for k, v in resp.headers.items() 
                        if k.lower() not in ['content-encoding', 'transfer-encoding', 'content-length', 'x-frame-options', 'content-security-policy']
                    }
                    return web.Response(body=body, status=resp.status, headers=response_headers)
        except Exception as e:
            return web.Response(status=500, text=f"Recaptcha proxy error: {str(e)}")

    # 3. Google reCAPTCHA Static Proxy (/gstatic_recaptcha/...)
    if path.startswith('/gstatic_recaptcha/'):
        rel = path.replace('/gstatic_recaptcha/', '')
        target_url = f"https://www.gstatic.com/recaptcha/{rel}"
        headers = {k: v for k, v in request.headers.items() if k.lower() not in ['host', 'content-length', 'accept-encoding']}
        headers['Host'] = 'www.gstatic.com'
        headers['Referer'] = 'https://nekto.me/'
        headers['Origin'] = 'https://nekto.me'

        try:
            async with aiohttp.ClientSession() as session:
                async with session.request(
                    method=request.method,
                    url=target_url,
                    headers=headers,
                    data=await request.read(),
                    allow_redirects=True,
                    ssl=False
                ) as resp:
                    body = await resp.read()
                    response_headers = {
                        k: v for k, v in resp.headers.items() 
                        if k.lower() not in ['content-encoding', 'transfer-encoding', 'content-length', 'x-frame-options', 'content-security-policy']
                    }
                    return web.Response(body=body, status=resp.status, headers=response_headers)
        except Exception as e:
            return web.Response(status=500, text=f"Gstatic proxy error: {str(e)}")

    # 4. Peer Isolated Proxy Requests (/peer/1/..., /peer/2/...)
    if path.startswith('/peer/'):
        match = re.match(r'/peer/(\d+)(/.*)?', path)
        if match:
            peer_id = match.group(1)
            subpath = match.group(2) or ''
            
            if subpath in ['', '/', '/audio', '/audiochat']:
                target_url = "https://nekto.me/audiochat"
            else:
                target_url = f"https://nekto.me{subpath}"

            headers = {k: v for k, v in request.headers.items() if k.lower() not in ['host', 'content-length', 'accept-encoding']}
            headers['Host'] = 'nekto.me'
            headers['Referer'] = 'https://nekto.me/audiochat'

            try:
                async with aiohttp.ClientSession() as session:
                    async with session.request(
                        method=request.method,
                        url=target_url,
                        headers=headers,
                        data=await request.read(),
                        allow_redirects=True,
                        ssl=False
                    ) as resp:
                        body = await resp.read()
                        content_type = resp.headers.get('Content-Type', '')

                        if 'html' in content_type:
                            text_body = body.decode('utf-8', errors='ignore')
                            script = build_inject_script(peer_id)

                            text_body = text_body.replace('https://www.google.com/recaptcha/', '/recaptcha_proxy/')
                            text_body = text_body.replace('//www.google.com/recaptcha/', '/recaptcha_proxy/')
                            text_body = text_body.replace('src="/audiochat/', f'src="/peer/{peer_id}/audiochat/')
                            text_body = text_body.replace('href="/audiochat/', f'href="/peer/{peer_id}/audiochat/')
                            text_body = text_body.replace('src="/main_assets/', f'src="/peer/{peer_id}/main_assets/')
                            text_body = text_body.replace('href="/main_assets/', f'href="/peer/{peer_id}/main_assets/')
                            text_body = text_body.replace('"/audiochat/', f'"/peer/{peer_id}/audiochat/')

                            if '<head>' in text_body:
                                text_body = text_body.replace('<head>', '<head>' + script, 1)
                            else:
                                text_body = script + text_body
                            body = text_body.encode('utf-8')

                        response_headers = {
                            k: v for k, v in resp.headers.items() 
                            if k.lower() not in ['content-encoding', 'transfer-encoding', 'content-length', 'x-frame-options', 'content-security-policy']
                        }
                        return web.Response(body=body, status=resp.status, headers=response_headers)
            except Exception as e:
                return web.Response(status=500, text=f"Proxy error: {str(e)}")

    # 5. Fallback Universal Proxy (Proxies EVERYTHING else to nekto.me)
    target_url = f"https://nekto.me{path}"
    headers = {k: v for k, v in request.headers.items() if k.lower() not in ['host', 'content-length', 'accept-encoding']}
    headers['Host'] = 'nekto.me'
    headers['Referer'] = 'https://nekto.me/audiochat'
    try:
        async with aiohttp.ClientSession() as session:
            async with session.request(
                method=request.method,
                url=target_url,
                headers=headers,
                data=await request.read(),
                allow_redirects=True,
                ssl=False
            ) as resp:
                body = await resp.read()
                response_headers = {
                    k: v for k, v in resp.headers.items() 
                    if k.lower() not in ['content-encoding', 'transfer-encoding', 'content-length', 'x-frame-options', 'content-security-policy']
                }
                return web.Response(body=body, status=resp.status, headers=response_headers)
    except Exception as e:
        return web.Response(status=500, text=f"Universal proxy error: {str(e)}")

app = web.Application()
app.router.add_route('*', '/{tail:.*}', proxy_handler)

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 8001))
    print(f"Starting NektoMeme Multi-Peer Isolated Proxy Server on port {port}...")
    web.run_app(app, port=port)
