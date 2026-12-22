// 广告必须死 BlockAds Surge 辅助脚本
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
  // case-0 
  0: { kind: "body", fn: function(o, body) { return body.split("</head>").join("</head><style>.swiperBox,.adBox,.ad,.adItem,.start-page-container,.n-container,.intercept-18,div.van-tabbar-item:first-of-type,div.van-tabbar-item:last-of-type{display:none!important}img.back{margin:40px!important}</style>"); } },
  // case-1 
  1: { kind: "json", fn: function(o, body) { delPath(o,"data.banner");delPath(o,"data.performFilmVip.userProfitList"); } },
  // case-2 
  2: { kind: "json", fn: function(o, body) { delPath(o,"data.feedCard"); } },
  // case-3 
  3: { kind: "json", fn: function(o, body) { delPath(o,"data.data.top.keywords"); } },
  // case-4 # ^https:\/\/github\.com\/ header-replace Accept-Language en-us
  4: { kind: "request", fn: function(o, body) { var h=Object.assign({},$request.headers);Object.keys(h).forEach(function(k){if(k.toLowerCase()==='accept-encoding')delete h[k];});h['Accept-Encoding']='identity';$done({headers:h}); } },
  // case-5 
  5: { kind: "json", fn: function(o, body) { delPath(o,"result.versionPopUp");delPath(o,"result.isShowSearchLabel");delPath(o,"result.isShowSearchFeedBack");delPath(o,"result.centerBannerAdvert");delPath(o,"result.programmaticAdvertising");delPath(o,"result.mattsData");delPath(o,"result.questionnaireMap");delPath(o,"result.appPullDownAdvert"); } },
  // case-6 
  6: { kind: "json", fn: function(o, body) { delPath(o,"result.banners"); } },
  // case-7 
  7: { kind: "json", fn: function(o, body) { if(o.result&&Array.isArray(o.result.returnList)){o.result.returnList=o.result.returnList.filter(function(x){return x&&x.tname==='userPart'&&!('adId' in x);});} } },
  // case-8 
  8: { kind: "json", fn: function(o, body) { delPath(o,"result.firstPersonActivity");delPath(o,"result.mainActivity");delPath(o,"result.brandZone");delPath(o,"result.imageAD2");delPath(o,"result.couponPopupInfo"); } },
  // case-9 # 移除球竞弹窗推广、我的页面推广、轮播广告
  9: { kind: "json", fn: function(o, body) { if(Array.isArray(o.data))o.data=[]; } },
  // case-10 # 移除球竞轮播广告
  10: { kind: "json", fn: function(o, body) { if(o.data&&typeof o.data==='object'&&Array.isArray(o.data.banners))o.data.banners=[]; } },
  // case-11 
  11: { kind: "json", fn: function(o, body) { if(o.code===200&&o.data&&typeof o.data==='object')o.data.canSignIn=0; } },
  // case-12 
  12: { kind: "json", fn: function(o, body) { if(o.data&&typeof o.data==='object')o.data.banners=[]; } },
  // case-13 # Reddit
  13: { kind: "json", fn: function(o, body) { return redditWalk(o); } },
  // case-14 
  14: { kind: "json", fn: function(o, body) { delPath(o,"data.returnValue.floatingBanner");delPath(o,"data.returnValue.searchShadeList"); } },
  // case-15 
  15: { kind: "json", fn: function(o, body) { if(o.data&&o.data.returnValue&&Array.isArray(o.data.returnValue.topTab)){o.data.returnValue.topTab=o.data.returnValue.topTab.filter(function(x){return x&&!x.activeImage;}).map(function(x){delete x.backgroundColor;return x;});} } },
  // case-16 
  16: { kind: "json", fn: function(o, body) { if(o.data&&o.data.nodes)o.data.nodes=filterNodes(o.data.nodes); } },
  // case-17 # 推栏
  17: { kind: "json", fn: function(o, body) { delPath(o,"data.splashConf");delPath(o,"data.splashConfNew"); } },
  // case-18 # 万达电影APP弹窗和搜索框信息流广告及小程序弹窗广告
  18: { kind: "json", fn: function(o, body) { if(o.data&&o.data.objects){['OpenAPP-&-FlashAD','InTheaters-&-BoxAD','NewHome-&-Search','NewHome-&-foatAd'].forEach(function(k){o.data.objects[k]=[];});} } },
  // case-19 
  19: { kind: "json", fn: function(o, body) { if(o.data&&typeof o.data==='object'){o.data.contentList=[];o.data.movieList=[];} } },
  // case-20 
  20: { kind: "body", fn: function(o, body) { return body.split("WX_index_mp-&-boxAD").join("\"fmz200\""); } },
  // case-21 
  21: { kind: "json", fn: function(o, body) { if(Array.isArray(o.multiplex_cells)){o.multiplex_cells=o.multiplex_cells.filter(function(c){var evs=c&&c.recommendation_cell?c.recommendation_cell.impression_sensor_events:null;if(!Array.isArray(evs))return true;return !evs.some(function(e){return e&&e.properties&&e.properties.target_type==='ad';});});} } },
  // case-22 
  22: { kind: "json", fn: function(o, body) { delPath(o,"content.recipe_ad");delPath(o,"content.splash_ad_req_time");delPath(o,"content.splash_sdk_ad_req_time");delPath(o,"content.splash_ad_lifecycle_interval");delPath(o,"content.waterfall_ad_feedback");delPath(o,"content.homepage_waterfall_test_ad_pos");delPath(o,"content.ad_app_look_around");delPath(o,"content.ad_sdk_text_removal_keywords"); } },
  // case-23 
  23: { kind: "json", fn: function(o, body) { if(Array.isArray(o.cells)){o.cells.forEach(function(c){if(c&&typeof c==='object'){delete c.side_slip_activity_cell;delete c.dish_square_cell;}});} } },
  // case-24 # 小米商城
  24: { kind: "json", fn: function(o, body) { delPath(o,"data.bottom.ad_info"); } },
  // case-25 # 首页净化
  25: { kind: "json", fn: function(o, body) { if(Array.isArray(o.data)){o.data=o.data.filter(function(x){return x&&['DISCOVERY_HEADER','DISCOVERY_BANNER','DISCOVERY_COVER_BANNER'].indexOf(x.type)<0;});} } },
  // case-26 # 发现页净化，只留为你推荐和榜单
  26: { kind: "json", fn: function(o, body) { if(Array.isArray(o.data)){o.data=o.data.filter(function(x){return x&&['DISCOVERY_HEADER','DISCOVERY_BANNER','DISCOVERY_COVER_BANNER','DISCOVERY_VIDEO_PODCAST','DISCOVERY_EPISODE_FEED'].indexOf(x.type)<0;});} } },
  // case-27 # 精选页净化，去掉顶部横栏、播客寻宝和 TA 们开始创作新播客
  27: { kind: "json", fn: function(o, body) { if(Array.isArray(o.data)){o.data=o.data.filter(function(x){return x&&x.type!=='DISCOVERY_HEADER'&&x.type!=='NEW_POWER'&&(x.type!=='PILOT'||((x.data&&x.data.title)||'')!=='TA们开始创作新播客');});} } },
  // case-28 # 移除小宇宙相关内容模块（相关节目/相关单集/搜索框推广位）
  28: { kind: "json", fn: function(o, body) { o.data=[]; } },
  // case-29 
  29: { kind: "body", fn: function(o, body) { return "{\"code\":0,\"success\":true,\"data\":{\"version\":1144,\"appVer\":20,\"url\":\"https://kelee.one/Resource/Zip/DREAME/d6996fee95380affdf740ee44a85fbe9___UNI__EDB922E.zip\",\"md5\":\"e0cc9cb77d9e0cf275e41e73dba3f988\",\"validDate\":\"\",\"changeLog\":\"\",\"status\":\"\"},\"msg\":\"操作成功\"}"; } },
  // case-30 
  30: { kind: "json", fn: function(o, body) { delPath(o,"data.appIconConfig"); } }
};

(function () {
  var m = /case-(\d+)/.exec(typeof $argument === 'string' ? $argument : '');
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
