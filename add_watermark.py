import os

# 水印HTML代码（仅版本号，非登录/首页用完整版）
watermark_simple = '''    <!-- 全局水印 -->
<div style="position:fixed;bottom:12px;left:16px;font-size:11px;color:rgba(0,0,0,0.10);z-index:999;pointer-events:none;font-family:system-ui,-apple-system,sans-serif;letter-spacing:0.2px;user-select:none;">
  {{ app_version }}
</div>
</body>
</html>'''

# 完整水印（登录页和首页用）
watermark_full = '''    <!-- 全局水印 -->
<div id="watermark" style="position:fixed;bottom:12px;left:16px;font-size:11px;color:rgba(0,0,0,0.10);z-index:999;pointer-events:none;font-family:system-ui,-apple-system,sans-serif;letter-spacing:0.2px;user-select:none;"></div>
<script>
function getDevice() {
    const ua = navigator.userAgent;
    const platform = navigator.platform || '';
    if (/iPad/i.test(ua) || (platform === 'MacIntel' && navigator.maxTouchPoints > 1)) return 'iPad';
    if (/iPhone/i.test(ua)) return 'iPhone';
    if (/Android/i.test(ua)) return 'Android';
    if (/Windows/i.test(ua) || platform === 'Win32' || platform === 'Win64') return 'PC (Windows)';
    if (/Mac/i.test(ua) || platform === 'MacIntel' || platform === 'MacPPC') return 'PC (macOS)';
    if (/Linux/i.test(ua) || platform === 'Linux') return 'PC (Linux)';
    return 'Web';
}
const version = '{{ app_version }}';
const path = window.location.pathname;
const isFull = path === '/' || path === '/index' || path === '/index/';
document.getElementById('watermark').textContent = isFull ? getDevice() + ' ' + version + ' Nuhub from pythonanywhere with CSTCloudDataCapsule' : version;
</script>
</body>
</html>'''

templates_dir = 'templates'

# 需要完整水印的页面
full_pages = ['login.html', 'index.html']

for filename in os.listdir(templates_dir):
    if not filename.endswith('.html'):
        continue

    filepath = os.path.join(templates_dir, filename)
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()

    if '<!-- 全局水印 -->' in content:
        print(f'⏭️ 已存在水印，跳过: {filename}')
        continue

    # 选择水印类型
    if filename in full_pages:
        watermark = watermark_full
    else:
        watermark = watermark_simple

    # 在最后一个 </body> 前插入水印
    new_content = content.replace('</body>', watermark)
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(new_content)
    print(f'✅ 已添加水印: {filename} ({ "完整" if filename in full_pages else "简版" })')
