"""Camera return / stalled encoder / same-photo retry regression. Run with local Vite at 5173.
All business endpoints are intercepted. No inventory data is written.
"""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect


def run():
    jpg = next((Path(__file__).resolve().parents[2] / 'samples').glob('*.jpg'))
    file = dict(name='capture.jpg', mimeType='image/jpeg', buffer=jpg.read_bytes())
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
        page.add_init_script('''localStorage.setItem('streamgear_identity', JSON.stringify({role:'tech',name:'camera-test'}));
          HTMLCanvasElement.prototype.toBlob = function () { window.encoderStalled = true };''')
        label_bodies, host_bodies = [], []
        snapshot = dict(room_id=1, batch_id=1, room_name='试拍', items=[], total_count=0, host_photos=[])

        def respond(route):
            url = route.request.url.split('?')[0]
            data = snapshot
            if url.endswith('/recognition/upload') or url.endswith('/host-photos/upload'):
                bodies = label_bodies if url.endswith('/recognition/upload') else host_bodies
                bodies.append(route.request.post_data_buffer)
                if len(bodies) == 1:
                    route.abort('internetdisconnected')
                    return
                data = dict(branch='green', duplicate=None) if bodies is label_bodies else dict(host_photo_id=1, shot_at='2026-12-13', photographer_name='camera-test')
            route.fulfill(json={'code':0,'message':'ok','data':data})
        page.route('**/api/v1/**', respond)
        base = os.environ.get('STREAMGEAR_UI_BASE', 'http://localhost:5173').rstrip('/')
        page.goto(f'{base}/h5/room?room_id=1&batch_id=1')
        label = page.locator('.inv__photo input[capture]')
        label.set_input_files(file)
        expect(page.get_by_text('已收到照片，正在处理…')).to_be_visible()
        page.wait_for_function('window.encoderStalled === true')
        expect(page.get_by_text('上传失败', exact=True)).to_be_visible(timeout=12000)
        page.get_by_role('button',name='重试',exact=True).click()
        expect(page.locator('.queue')).to_have_count(0)
        assert len(label_bodies) == 2 and all(file['buffer'] in b for b in label_bodies)

        # Camera app returned focus with a valid FileList but neither input nor change fired.
        with page.expect_file_chooser():
            page.get_by_role('button',name='拍主机',exact=True).click()
        page.locator('.host-photo input[capture]').evaluate('''el => {
          const dt = new DataTransfer();dt.items.add(new File(['camera-file'], 'host.jpg', {type:'image/jpeg'}));
          el.files=dt.files; window.dispatchEvent(new Event('focus'));
        }''')
        retry = page.get_by_role('button',name='重试这张照片'); expect(retry).to_be_visible()
        page.locator('.host-photo input[capture]').dispatch_event('change')
        assert len(host_bodies) == 1
        retry.click();expect(retry).to_have_count(0)
        import re
        ids=[re.search(rb'name="request_id"\r\n\r\n([^\r]+)',b).group(1) for b in host_bodies]
        assert len(ids)==2 and ids[0]==ids[1]
        browser.close()


if __name__ == '__main__':
    run()
    print('Camera return, stalled encoder, same-photo retry: passed')
