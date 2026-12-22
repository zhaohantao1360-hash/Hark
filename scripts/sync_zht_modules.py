#!/usr/bin/env python3
"""每周自动重新转换 One 与广告必须死 BlockAds 的 Surge 模块（zht 页面静态自托管）。

上游：
  One       https://one-api.zzxu.de/one/one.lpx（须 Loon UA，否则 302 到 loon:// 导入链接）
  BlockAds  https://kelvinlab.wuyra.com/Lpx/BlockAds.lpx（Loon 新 DSL 语法）

安全原则：抓取失败、出现无法转换的行、jq 规则无手工等价、数量异常时
直接 exit 1 且不写任何文件，仓库里保留上一版可用模块，等人工处理。
BlockAds 的 jq 规则靠 JQ_CASES 手工等价表转换；上游新增 jq 时本脚本会
报错停下，需要人工补一条等价 JS 后再跑。
"""
import re, json, sys, os
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SURGE_DIR = os.path.join(ROOT, 'surge')
HELPER_URL = 'https://raw.githubusercontent.com/zhaohantao1360-hash/Hark/refs/heads/main/surge/BlockAds-helper.js'
LOON_UA = 'Loon/3.5.1 CFNetwork/1568.200.51 Darwin/24.1.0'

# jq -> JS 手工等价（function(o) 修改解析后的 JSON），key 为 URL 正则片段
JQ_CASES = [
 ('api\\.bevol\\.com\\/appmain\\/app\\/home\\/feed',
  "if(o.result&&Array.isArray(o.result.returnList)){o.result.returnList=o.result.returnList.filter(function(x){return x&&x.tname==='userPart'&&!('adId' in x);});}"),
 ('gateway-api\\.yizhilive\\.com\\/api\\/v2\\/index\\/carouses',
  "if(Array.isArray(o.data))o.data=[];"),
 ('gateway-api\\.yizhilive\\.com\\/api\\/v3\\/index\\/all',
  "if(o.data&&typeof o.data==='object'&&Array.isArray(o.data.banners))o.data.banners=[];"),
 ('gateway-api\\.yizhilive\\.com\\/api\\/v2\\/mine\\/userInfo',
  "if(o.code===200&&o.data&&typeof o.data==='object')o.data.canSignIn=0;"),
 ('gateway-api\\.yizhilive\\.com\\/api\\/v3\\/column\\/all',
  "if(o.data&&typeof o.data==='object')o.data.banners=[];"),
 ('gql(-fed)?\\.reddit\\.com',
  "return redditWalk(o);"),
 ('mtop\\.film\\.mtopintegrationapi\\.homeconfig',
  "if(o.data&&o.data.returnValue&&Array.isArray(o.data.returnValue.topTab)){o.data.returnValue.topTab=o.data.returnValue.topTab.filter(function(x){return x&&!x.activeImage;}).map(function(x){delete x.backgroundColor;return x;});}"),
 ('mtop\\.film\\.life\\.aristotle\\.get',
  "if(o.data&&o.data.nodes)o.data.nodes=filterNodes(o.data.nodes);"),
 ('misc-api-prd-mx\\.wandafilm\\.com\\/commend\\/common_banner_batch',
  "if(o.data&&o.data.objects){['OpenAPP-&-FlashAD','InTheaters-&-BoxAD','NewHome-&-Search','NewHome-&-foatAd'].forEach(function(k){o.data.objects[k]=[];});}"),
 ('front-gateway-c\\.wandafilm\\.com\\/content\\/search_input_integrate',
  "if(o.data&&typeof o.data==='object'){o.data.contentList=[];o.data.movieList=[];}"),
 ('paged_waterfall_recommendations',
  "if(Array.isArray(o.multiplex_cells)){o.multiplex_cells=o.multiplex_cells.filter(function(c){var evs=c&&c.recommendation_cell?c.recommendation_cell.impression_sensor_events:null;if(!Array.isArray(evs))return true;return !evs.some(function(e){return e&&e.properties&&e.properties.target_type==='ad';});});}"),
 ('paged_homepage_ranking_list_section_v2',
  "if(Array.isArray(o.cells)){o.cells.forEach(function(c){if(c&&typeof c==='object'){delete c.side_slip_activity_cell;delete c.dish_square_cell;}});}"),
 ('api\\.xiaoyuzhoufm\\.com\\/v1\\/discovery-feed\\/list',
  "if(Array.isArray(o.data)){o.data=o.data.filter(function(x){return x&&['DISCOVERY_HEADER','DISCOVERY_BANNER','DISCOVERY_COVER_BANNER'].indexOf(x.type)<0;});}"),
 ('api\\.xiaoyuzhoufm\\.com\\/v1\\/tab\\/discovery\\/list',
  "if(Array.isArray(o.data)){o.data=o.data.filter(function(x){return x&&['DISCOVERY_HEADER','DISCOVERY_BANNER','DISCOVERY_COVER_BANNER','DISCOVERY_VIDEO_PODCAST','DISCOVERY_EPISODE_FEED'].indexOf(x.type)<0;});}"),
 ('api\\.xiaoyuzhoufm\\.com\\/v1\\/tab\\/featured\\/list',
  "if(Array.isArray(o.data)){o.data=o.data.filter(function(x){return x&&x.type!=='DISCOVERY_HEADER'&&x.type!=='NEW_POWER'&&(x.type!=='PILOT'||((x.data&&x.data.title)||'')!=='TA们开始创作新播客');});}"),
 ('related-podcast|related-episode|operation-resource',
  "o.data=[];"),
]


def fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent': LOON_UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode('utf-8')


def convert_one(text):
    meta = {}
    for line in text.splitlines():
        m = re.match(r'#!(\w+)\s*=\s*(.*)', line)
        if m:
            meta[m.group(1)] = m.group(2).strip()
    pat = re.search(r'http-request (\S+) script-path=(\S+?),', text)
    hosts_m = re.search(r'hostname = (.+)', text)
    if not pat or not hosts_m:
        raise ValueError('One.lpx 结构异常：找不到 script 行或 hostname')
    hosts = [h.strip() for h in hosts_m.group(1).split(',') if h.strip()]
    if len(hosts) < 5:
        raise ValueError(f'One hostname 数量异常：{len(hosts)}')
    desc = meta.get('desc', 'One一个 解锁点播去除广告')
    return f"""#!name={meta.get('name', 'One')}
#!desc={desc} 静态转换版，每周自动同步上游域名。
#!icon={meta.get('icon', '')}

[Script]
One解锁插件 = type=http-request,pattern={pat.group(1)},requires-body=true,script-path={pat.group(2)}

[MITM]
hostname = %APPEND% {', '.join(hosts)}
"""


def parse_dsl(line):
    m = re.match(r'^(request|response) if \$\{url\} ~= /', line)
    if not m:
        return None
    kind = m.group(1)
    i = m.end()
    pat = []
    while i < len(line):
        c = line[i]
        if c == '\\' and i + 1 < len(line):
            pat.append(line[i:i+2]); i += 2; continue
        if c == '/':
            break
        pat.append(c); i += 1
    pattern = ''.join(pat)
    i += 1
    flags = ''
    while i < len(line) and line[i].isalpha():
        flags += line[i]; i += 1
    rest = line[i:].strip()
    m2 = re.match(r'as (\w+) then (.+)$', rest)
    if m2:
        return kind, pattern, flags, m2.group(1), m2.group(2)
    m3 = re.match(r'then (.+)$', rest)
    if not m3:
        return None
    return kind, pattern, flags, None, m3.group(1)


def surge_pat(pattern, flags):
    return ('(?i)' + pattern) if 'i' in flags else pattern


def convert_blockads(text):
    sections = {}
    cur = 'header'
    sections[cur] = []
    for line in text.splitlines():
        m = re.match(r'^\[(.+)\]\s*$', line)
        if m:
            cur = m.group(1).strip()
            sections[cur] = []
        else:
            sections[cur].append(line)

    rules, url_rewrites, header_rewrites, scripts = [], [], [], []
    helper_cases = []
    unconverted = []
    used_names = {}

    def script_name(base):
        n = used_names.get(base, 0) + 1
        used_names[base] = n
        return base if n == 1 else f'{base}-{n}'

    def add_helper(kind, pattern, flags, js, comment):
        idx = len(helper_cases)
        helper_cases.append((kind, js, comment))
        typ = 'http-request' if kind == 'request' else 'http-response'
        name = script_name('BlockAds-' + ('Req' if kind == 'request' else 'JSON' if kind == 'json' else 'Body'))
        rb = '' if kind == 'request' else ',requires-body=true'
        scripts.append((comment, f'{name} = type={typ},pattern={surge_pat(pattern, flags)}{rb},argument=case-{idx},script-path={HELPER_URL}'))

    comment = ''
    for line in sections.get('Rule', []):
        s = line.strip()
        if not s:
            continue
        if s.startswith('#'):
            comment = s
            continue
        rules.append((comment, re.sub(r'\s*,\s*', ',', s)))
        comment = ''

    for sec in ('Rewrite', 'Script'):
        comment = ''
        for line in sections.get(sec, []):
            s = line.strip()
            if not s:
                continue
            if s.startswith('#'):
                comment = s
                continue
            parsed = parse_dsl(s)
            if not parsed:
                unconverted.append((sec, s))
                continue
            kind, pattern, flags, cap, action = parsed
            sp = surge_pat(pattern, flags)
            if action == 'reject(200)':
                url_rewrites.append((comment, f'{sp} - reject-200'))
            elif action == 'reject_dict(200)':
                url_rewrites.append((comment, f'{sp} - reject-dict'))
            elif action.startswith('redirect('):
                m = re.match(r'redirect\((\d+),\s*"(.*)"\)$', action)
                target = m.group(2)
                if cap:
                    target = re.sub(r'\$\{' + cap + r'\.(\d+)\}', r'$\1', target)
                url_rewrites.append((comment, f'{sp} {target} {m.group(1)}'))
            elif action.startswith('script('):
                m = re.match(r'script\("([^"]+)"\)(?: with (.+))?$', action)
                url, opts = m.group(1), m.group(2) or ''
                tag = re.search(r'tag="([^"]+)"', opts)
                name = script_name(tag.group(1) if tag else 'BlockAds-Script')
                typ = 'http-request' if kind == 'request' else 'http-response'
                parts = [f'type={typ}', f'pattern={sp}']
                if 'requires_body=true' in opts:
                    parts.append('requires-body=true')
                tm = re.search(r'timeout=(\d+)', opts)
                if tm:
                    parts.append(f'timeout={tm.group(1)}')
                parts.append(f'script-path={url}')
                scripts.append((comment, f'{name} = ' + ','.join(parts)))
            elif action.startswith('response.json.delete('):
                inner = action[len('response.json.delete('):-1]
                paths = json.loads(inner) if inner.startswith('[') else [json.loads(inner)]
                js = ''.join(f"delPath(o,{json.dumps(p)});" for p in paths)
                add_helper('json', pattern, flags, js, comment)
            elif action.startswith('response.json.jq('):
                matched = [js for frag, js in JQ_CASES if frag in pattern]
                if len(matched) != 1:
                    unconverted.append((sec, 'JQ 无手工等价（需人工补 JQ_CASES）: ' + s[:160]))
                else:
                    add_helper('json', pattern, flags, matched[0], comment)
            elif action.startswith('response.body.replace('):
                inner = action[len('response.body.replace('):-1]
                parts, inq, curp = [], False, ''
                for ch in inner:
                    if ch == '"' and not curp.endswith('\\'):
                        inq = not inq
                    if ch == ',' and not inq:
                        parts.append(curp); curp = ''
                    else:
                        curp += ch
                parts.append(curp)
                old = parts[0].strip()
                old = json.loads(old) if old.startswith('"') else old
                new = json.loads(parts[1].strip())
                js = f"return body.split({json.dumps(old, ensure_ascii=False)}).join({json.dumps(new, ensure_ascii=False)});"
                add_helper('body', pattern, flags, js, comment)
            elif action.startswith('response.body.mock('):
                m = re.match(r'response\.body\.mock\("json",\s*`(.*)`(?:,\s*\d+)?\)$', action)
                if not m:
                    unconverted.append((sec, s))
                else:
                    js = f"return {json.dumps(m.group(1), ensure_ascii=False)};"
                    add_helper('body', pattern, flags, js, comment)
            elif action.startswith('request.header.set('):
                m = re.match(r'request\.header\.set\("([^"]+)",\s*"([^"]*)"\)$', action)
                header_rewrites.append((comment, f'http-request {sp} header-replace {m.group(1)} {m.group(2)}'))
            elif action.startswith('request.header.add('):
                m = re.match(r'request\.header\.add\((\[.*\]),\s*(\[.*\])\)$', action)
                names, values = json.loads(m.group(1)), json.loads(m.group(2))
                for n, v in zip(names, values):
                    header_rewrites.append((comment, f'http-request {sp} header-add {n} {v}'))
            elif action.startswith('request.header.replace('):
                add_helper('request', pattern, flags,
                           "var h=Object.assign({},$request.headers);Object.keys(h).forEach(function(k){if(k.toLowerCase()==='accept-encoding')delete h[k];});h['Accept-Encoding']='identity';$done({headers:h});",
                           comment)
            else:
                unconverted.append((sec, s))
            comment = ''

    if unconverted:
        for sec, s in unconverted:
            print(f'无法转换 [{sec}] {s[:160]}', file=sys.stderr)
        raise ValueError(f'BlockAds 有 {len(unconverted)} 行无法转换，保留旧版')

    hosts = []
    for line in sections.get('MITM', []):
        m = re.match(r'\s*hostname\s*=\s*(.+)', line)
        if m:
            for h in m.group(1).split(','):
                h = h.strip()
                if h and h not in hosts:
                    hosts.append(h)

    if len(rules) < 50 or len(url_rewrites) < 30 or len(scripts) < 20 or len(hosts) < 20:
        raise ValueError(f'BlockAds 数量异常 rules={len(rules)} rewrites={len(url_rewrites)} '
                         f'scripts={len(scripts)} hosts={len(hosts)}，保留旧版')

    meta = {}
    for line in sections['header']:
        m = re.match(r'#!(\w+)\s*=\s*(.*)', line)
        if m:
            meta[m.group(1)] = m.group(2).strip()

    out = []
    out.append(f"#!name={meta.get('name', '广告必须死')}")
    out.append(f"#!desc={meta.get('desc', '')} 静态转换自作者 Loon 插件（{meta.get('date', '')} 版，每周自动同步上游）；jq 规则已手工等价转换为 JS，脚本仍引用作者原版。")
    out.append(f"#!author={meta.get('author', '')}")
    out.append(f"#!homepage={meta.get('homepage', '')}")
    out.append(f"#!icon={meta.get('icon', '')}")
    for title, items in (('[Rule]', rules), ('[URL Rewrite]', url_rewrites),
                         ('[Header Rewrite]', header_rewrites), ('[Script]', scripts)):
        out.append('')
        out.append(title)
        for c, r in items:
            if c:
                out.append(c)
            out.append(r)
    out.append('')
    out.append('[MITM]')
    out.append('hostname = %APPEND% ' + ', '.join(hosts))
    out.append('')
    module = '\n'.join(out)

    cases_js = []
    for i, (kind, js, comment) in enumerate(helper_cases):
        cases_js.append(f'  // case-{i} {comment}\n  {i}: {{ kind: "{kind}", fn: function(o, body) {{ {js} }} }}')
    helper = HELPER_TEMPLATE.replace('__CASES__', ',\n'.join(cases_js))
    stats = (f'rules={len(rules)} url_rewrites={len(url_rewrites)} '
             f'header_rewrites={len(header_rewrites)} scripts={len(scripts)} '
             f'helper_cases={len(helper_cases)} mitm_hosts={len(hosts)}')
    return module, helper, stats


HELPER_TEMPLATE = """// 广告必须死 BlockAds Surge 辅助脚本
// Loon 版 response.json.delete / response.body.replace / response.body.mock / response.json.jq
// 在 Surge 无原生等价，静态转换时手工等价为 JS，按模块 argument=case-N 分发。
// 原插件作者见 BlockAds.sgmodule 头部；本文件由 scripts/sync_zht_modules.py 自动生成，勿手改。

function delPath(o, path) {
  var ks = path.split('.'), cur = o;
  for (var i = 0; i < ks.length - 1; i++) {
    if (!cur || typeof cur !== 'object') return;
    cur = cur[ks[i]];
  }
  if (cur && typeof cur === 'object') delete cur[ks[ks.length - 1]];
}

function filterNodes(nodes) {
  if (!Array.isArray(nodes)) return nodes;
  var out = [];
  nodes.forEach(function (n) {
    var cid = n && n.data ? n.data.componentId : undefined;
    if (cid && typeof cid === 'string' && (cid.indexOf('tpp_banner') >= 0 || cid === 'tpp_guess_like')) return;
    if (n && typeof n === 'object' && n.nodes) n.nodes = filterNodes(n.nodes);
    out.push(n);
  });
  return out;
}

var EMPTY = { __empty: true };
function redditWalk(v) {
  var i, k, r, out;
  if (Array.isArray(v)) {
    out = [];
    for (i = 0; i < v.length; i++) { r = redditWalk(v[i]); if (r !== EMPTY) out.push(r); }
    return out;
  }
  if (v && typeof v === 'object') {
    out = {};
    for (k in v) { if (Object.prototype.hasOwnProperty.call(v, k)) { r = redditWalk(v[k]); if (r !== EMPTY) out[k] = r; } }
    if (out.isNsfw === true) out.isNsfw = false;
    if (out.isNsfwMediaBlocked === true) out.isNsfwMediaBlocked = false;
    if (out.isNsfwContentShown === false) out.isNsfwContentShown = true;
    if (Array.isArray(out.commentsPageAds)) out.commentsPageAds = [];
    if (out.node && typeof out.node === 'object' && Array.isArray(out.node.cells) &&
        out.node.cells.some(function (c) { return c && (c.__typename === 'AdMetadataCell' || c.isAdPost === true); })) return EMPTY;
    if (out.node && typeof out.node === 'object' && out.node.adPayload && typeof out.node.adPayload === 'object') return EMPTY;
    if (out.__typename === 'AdPost') return EMPTY;
    return out;
  }
  return v;
}

var CASES = {
__CASES__
};

(function () {
  var m = /case-(\\d+)/.exec(typeof $argument === 'string' ? $argument : '');
  var c = m ? CASES[m[1]] : null;
  if (!c) { $done({}); return; }
  try {
    if (c.kind === 'request') { c.fn(null, null); return; }
    var body = $response.body || '';
    if (c.kind === 'body') {
      var nb = c.fn(null, body);
      $done({ body: typeof nb === 'string' ? nb : body });
      return;
    }
    var obj = JSON.parse(body);
    var r = c.fn(obj, body);
    $done({ body: JSON.stringify(r === undefined ? obj : r) });
  } catch (e) {
    $done({});
  }
})();
"""


def main():
    # 先全部抓取+转换成功，再写文件；任一步失败都不动仓库里的旧版
    one_module = convert_one(fetch('https://one-api.zzxu.de/one/one.lpx'))
    block_module, helper, stats = convert_blockads(fetch('https://kelvinlab.wuyra.com/Lpx/BlockAds.lpx'))
    os.makedirs(SURGE_DIR, exist_ok=True)
    with open(os.path.join(SURGE_DIR, 'One.sgmodule'), 'w', encoding='utf-8') as f:
        f.write(one_module)
    with open(os.path.join(SURGE_DIR, 'BlockAds.sgmodule'), 'w', encoding='utf-8') as f:
        f.write(block_module)
    with open(os.path.join(SURGE_DIR, 'BlockAds-helper.js'), 'w', encoding='utf-8') as f:
        f.write(helper)
    print('One.sgmodule / BlockAds.sgmodule / BlockAds-helper.js 已重新生成')
    print('BlockAds:', stats)


if __name__ == '__main__':
    main()
