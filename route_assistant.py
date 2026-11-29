import json
import math
import os
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

TITLE = '路线规划与离线测试助手'
DEFAULTS = {
    'MuMu CLI路径': r'D:\云悦跑圈\MuMuPlayer\nx_main\mumu-cli.exe',
    '模拟器编号': '0',
    '中心经度 BD09': '113.537321',
    '中心纬度 BD09': '34.815870',
    '每像素米数': '0.515555556',
    '距离（公里）': '3',
    '配速（分:秒/公里）': '5:00',
}

class RoutePlanner:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title(TITLE)
        self.root.geometry('980x760')
        self.points = []
        self.vars = {}
        self.status = tk.StringVar(value='离线模式：规划与导出不会向悦跑圈或模拟器发送位置。')

        form = ttk.Frame(self.root, padding=10)
        form.pack(fill='x')
        for row, (label, value) in enumerate(DEFAULTS.items()):
            ttk.Label(form, text=label, width=24).grid(row=row, column=0, sticky='w', pady=2)
            var = tk.StringVar(value=value)
            self.vars[label] = var
            ttk.Entry(form, textvariable=var).grid(row=row, column=1, sticky='ew', pady=2)
        form.columnconfigure(1, weight=1)

        ttk.Label(self.root, text='左键添加路线点，右键撤销；默认路线为闭合椭圆。').pack(anchor='w', padx=10)
        self.canvas = tk.Canvas(self.root, bg='#e7f2eb', height=380)
        self.canvas.pack(fill='both', expand=True, padx=10, pady=8)
        self.canvas.bind('<Button-1>', self.add_point)
        self.canvas.bind('<Button-3>', self.undo_point)

        buttons = ttk.Frame(self.root, padding=10)
        buttons.pack(fill='x')
        for label, action in (
            ('默认椭圆', self.default_route), ('清空', self.clear_route),
            ('计算计划', self.calculate), ('导出 JSON', self.export_json),
            ('导出 GPX', self.export_gpx), ('导入 JSON', self.import_json),
            ('检查 MuMu', self.check_mumu),
        ):
            ttk.Button(buttons, text=label, command=action).pack(side='left', padx=3)
        ttk.Label(self.root, textvariable=self.status, wraplength=940).pack(fill='x', padx=12, pady=(0, 12))
        self.root.after(200, self.default_route)
        self.root.mainloop()

    def add_point(self, event):
        self.points.append((event.x - self.canvas.winfo_width()/2, self.canvas.winfo_height()/2 - event.y))
        self.draw()

    def undo_point(self, _event):
        if self.points:
            self.points.pop()
            self.draw()

    def clear_route(self):
        self.points = []
        self.draw()

    def default_route(self):
        self.points = []
        for i in range(81):
            a = 2 * math.pi * i / 80
            self.points.append((73.8 * math.cos(a), 76.5 * (1 if math.sin(a) >= 0 else -1) + 73.8 * math.sin(a)))
        self.draw()

    def draw(self):
        self.canvas.delete('all')
        cx, cy = self.canvas.winfo_width()/2, self.canvas.winfo_height()/2
        self.canvas.create_line(cx-8, cy, cx+8, cy, fill='gray')
        self.canvas.create_line(cx, cy-8, cx, cy+8, fill='gray')
        if len(self.points) > 1:
            coords = [v for x, y in self.points + [self.points[0]] for v in (cx+x, cy-y)]
            self.canvas.create_line(*coords, fill='#e64255', width=3)

    def calculate_plan(self):
        if len(self.points) < 3:
            raise ValueError('路线至少需要三个点。')
        try:
            scale = float(self.vars['每像素米数'].get())
            distance_km = float(self.vars['距离（公里）'].get())
            center_lon = float(self.vars['中心经度 BD09'].get())
            center_lat = float(self.vars['中心纬度 BD09'].get())
            pace_text = self.vars['配速（分:秒/公里）'].get().strip()
            minutes_text, seconds_text = pace_text.split(':', 1)
            minutes, seconds = int(minutes_text), int(seconds_text)
        except (ValueError, TypeError):
            raise ValueError('请检查数字格式；配速格式应为 分:秒/公里，例如 5:00。')
        if scale <= 0 or distance_km <= 0:
            raise ValueError('比例和距离必须大于 0。')
        if minutes < 0 or not 0 <= seconds < 60 or minutes * 60 + seconds <= 0:
            raise ValueError('配速必须是有效正数，秒数应在 00 至 59 之间。')
        if not -180 <= center_lon <= 180 or not -85 < center_lat < 85:
            raise ValueError('中心坐标超出有效范围。')

        route_m = [(x*scale, y*scale) for x, y in self.points]
        edges = [math.dist(route_m[i], route_m[(i+1) % len(route_m)]) for i in range(len(route_m))]
        lap_m = sum(edges)
        if lap_m < 1:
            raise ValueError('路线长度过短，请添加或调整路线点。')
        pace_seconds = minutes * 60 + seconds
        return {
            'points_px': [[round(x, 4), round(y, 4)] for x, y in self.points],
            'scale_m_per_px': scale,
            'center_bd09': {'longitude': center_lon, 'latitude': center_lat},
            'lap_m': lap_m,
            'distance_m': distance_km * 1000,
            'distance_km': distance_km,
            'pace_seconds_per_km': pace_seconds,
            'planned_duration_seconds': distance_km * pace_seconds,
            'planned_laps': distance_km * 1000 / lap_m,
        }

    def calculate(self):
        try:
            plan = self.calculate_plan()
            self.status.set(
                f"计划：单圈 {plan['lap_m']:.1f} 米；{plan['planned_laps']:.2f} 圈；"
                f"{plan['distance_km']:.2f} 公里；预计 {plan['planned_duration_seconds']/60:.2f} 分钟。"
                ' 这是路线规划结果，不是运动记录。'
            )
        except ValueError as exc:
            messagebox.showerror('参数错误', str(exc))

    def export_json(self):
        try:
            plan = self.calculate_plan()
        except ValueError as exc:
            messagebox.showerror('无法导出', str(exc))
            return
        path = filedialog.asksaveasfilename(defaultextension='.json', filetypes=[('JSON', '*.json')])
        if not path:
            return
        plan['settings'] = {key: var.get() for key, var in self.vars.items()}
        with open(path, 'w', encoding='utf-8') as handle:
            json.dump(plan, handle, ensure_ascii=False, indent=2)
        self.status.set(f'已导出离线计划：{path}')

    def export_gpx(self):
        try:
            plan = self.calculate_plan()
        except ValueError as exc:
            messagebox.showerror('无法导出', str(exc))
            return
        path = filedialog.asksaveasfilename(defaultextension='.gpx', filetypes=[('GPX', '*.gpx')])
        if not path:
            return
        lon0 = plan['center_bd09']['longitude']
        lat0 = plan['center_bd09']['latitude']
        coords = []
        for x_px, y_px in plan['points_px'] + [plan['points_px'][0]]:
            x_m, y_m = x_px*plan['scale_m_per_px'], y_px*plan['scale_m_per_px']
            lon = lon0 + x_m/(111320*math.cos(math.radians(lat0)))
            lat = lat0 + y_m/110940
            coords.append(f'<trkpt lat="{lat:.8f}" lon="{lon:.8f}"/>')
        xml = '<?xml version="1.0" encoding="UTF-8"?>\\n<gpx version="1.1" creator="Offline Route Planner" xmlns="http://www.topografix.com/GPX/1/1"><trk><name>Planned test route</name><trkseg>' + ''.join(coords) + '</trkseg></trk></gpx>\\n'
        with open(path, 'w', encoding='utf-8') as handle:
            handle.write(xml)
        self.status.set(f'已导出离线 GPX 路线：{path}')

    def import_json(self):
        path = filedialog.askopenfilename(filetypes=[('JSON', '*.json')])
        if not path:
            return
        try:
            with open(path, encoding='utf-8') as handle:
                data = json.load(handle)
            raw_points = data.get('points_px', data.get('points'))
            if not isinstance(raw_points, list) or len(raw_points) < 3:
                raise ValueError('文件中没有至少三个路线点。')
            points = [(float(p[0]), float(p[1])) for p in raw_points]
            if not all(math.isfinite(v) for point in points for v in point):
                raise ValueError('路线点包含无效数字。')
            settings = data.get('settings', {})
            self.points = points
            for key, value in settings.items():
                if key in self.vars:
                    self.vars[key].set(str(value))
            self.draw()
            self.calculate()
        except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
            messagebox.showerror('导入失败', str(exc))

    def check_mumu(self):
        cli = self.vars['MuMu CLI路径'].get().strip()
        if not os.path.isfile(cli):
            messagebox.showerror('MuMu 未找到', f'找不到 MuMu CLI：\\n{cli}\\n\\n当前运行模式为离线规划；此检查不会启动模拟器或发送位置。')
            return
        self.status.set(f'已找到 MuMu CLI：{cli}。此按钮只检查文件，不会启动定位回放。')

if __name__ == '__main__':
    RoutePlanner()
