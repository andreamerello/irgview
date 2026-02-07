import wx
import cv2
import infiray_irg
from pathlib import Path
import numpy

import wx.lib.newevent
EventSelect, EVT_SELECT = wx.lib.newevent.NewCommandEvent()
EventMove, EVT_MOVE = wx.lib.newevent.NewCommandEvent()

class SliderPanel(wx.Panel):
    def __init__(self, parent):
        wx.Panel.__init__(self, parent)
        sizer = wx.BoxSizer(wx.HORIZONTAL)
        self.SetSizer(sizer)
        self.slider = wx.Slider(self, wx.ID_ANY, 0, -20, 150)
        self.text = wx.TextCtrl(self, wx.ID_ANY, size=(40,20))#, validator=wx.IntegerValidator)
        self.text.SetValue(str(0))
        sizer.Add(self.slider, 1, wx.ALL | wx.EXPAND)
        sizer.Add(self.text)
        self.Bind(wx.EVT_SLIDER, self.on_slider)
        self.Bind(wx.EVT_TEXT, self.on_text)

    def set_value(self, val):
        self.slider.SetValue(val)
        self.text.SetValue(str(val))

    def get_value(self):
        return self.slider.GetValue()

    def on_slider(self, evt):
        self.text.SetValue(str(self.slider.GetValue()))
        evt.Skip()

    def on_text(self, evt):
        try:
            v = int(self.text.GetValue())
        except:
            return
        self.slider.SetValue(v)

class MainWindow(wx.Frame):

    TEMP_LABEL_FMT = "{:.2f} C"

    def __init__(self):
        wx.Frame.__init__(self, None, title="irgview", size=(640,480))
        self.image = None
        self.sharpen = False
        self.clahe = False
        self.top_sizer = wx.BoxSizer(wx.VERTICAL)
        self.SetSizer(self.top_sizer)

        self.main_panel = wx.Panel(self)
        self.top_sizer.Add(self.main_panel, 1, wx.ALL | wx.EXPAND)
        main_sizer = wx.BoxSizer(wx.VERTICAL)
        self.main_panel.SetSizer(main_sizer)

        self.ctl_panel = wx.Panel(self.main_panel)
        ctl_sizer = wx.BoxSizer(wx.HORIZONTAL)
        self.ctl_panel.SetSizer(ctl_sizer)

        self.palette = wx.RadioBox(self.ctl_panel, label="color map",
                                   choices=['Inferno', 'Jet', 'Grayscale'],
                                   style=wx.RA_HORIZONTAL)
        self.sharpen_button = wx.ToggleButton(self.ctl_panel, label='sharpen')
        self.clahe_button = wx.ToggleButton(self.ctl_panel, label='clahe')
        self.reset_zoom = wx.Button(self.ctl_panel, label='reset zoom')

        ctl_sizer.Add(self.palette)
        ctl_sizer.Add(self.sharpen_button, 0, wx.ALL | wx.ALIGN_BOTTOM, 10)
        ctl_sizer.Add(self.clahe_button, 0, wx.ALL | wx.ALIGN_BOTTOM, 10)
        ctl_sizer.Add(self.reset_zoom, 0, wx.ALL | wx.ALIGN_BOTTOM, 10)
        main_sizer.Add(self.ctl_panel)

        self.temp_label = wx.StaticText(self.main_panel, label=self.TEMP_LABEL_FMT.format(0.0))
        self.cv_image = CvImage(self.main_panel)

        main_sizer.Add(self.temp_label)
        main_sizer.Add(self.cv_image, 1, wx.ALL | wx.EXPAND)
        tune_sizer = wx.BoxSizer(wx.HORIZONTAL)

        self.tune_panel = wx.Panel(self.main_panel)
        self.tune_panel.SetSizer(tune_sizer)
        main_sizer.Add(self.tune_panel, 0, wx.ALL | wx.EXPAND)

        self.min_slider = SliderPanel(self.tune_panel)
        self.max_slider = SliderPanel(self.tune_panel)
        self.auto_button = wx.Button(self.tune_panel, label="Auto")

        tune_sizer.Add(self.min_slider, 1, wx.ALL | wx.EXPAND)
        tune_sizer.Add(self.max_slider, 1, wx.ALL | wx.EXPAND)
        tune_sizer.Add(self.auto_button)

        menubar = wx.MenuBar()

        menu = wx.Menu()
        m_open = menu.Append(wx.ID_ANY, "Open IRG file")
        self.Bind(wx.EVT_MENU, self.on_open, m_open)

        menubar.Append(menu, "&File")

        self.SetMenuBar(menubar)
        self.Show()
        self.CentreOnParent(wx.BOTH)

        #self.load_image('topdon.irg')
        self.top_sizer.Layout()

        self.Bind(wx.EVT_SLIDER, self.on_slider)
        self.palette_idx = 0
        self.palette.Bind(wx.EVT_RADIOBOX, self.on_palette)
        self.reset_zoom.Bind(wx.EVT_BUTTON, self.on_reset_zoom)
        self.auto_button.Bind(wx.EVT_BUTTON, self.on_auto)
        self.sharpen_button.Bind(wx.EVT_TOGGLEBUTTON, self.on_sharpen)
        self.clahe_button.Bind(wx.EVT_TOGGLEBUTTON, self.on_clahe)
        self.cv_image.Bind(EVT_SELECT, self.on_select)
        self.cv_image.Bind(EVT_MOVE, self.on_move)

    def on_move(self, evt):
        temp = self.image[evt.attr1[1], evt.attr1[0]]
        self.temp_label.SetLabel(self.TEMP_LABEL_FMT.format(temp))

    def on_reset_zoom(self, evt):
        self.image = self.orig_image
        self.render_image()

    def on_select(self, evt):
        start, end = evt.attr1
        button = evt.attr2
        x1 = start[0]
        y1 = start[1]
        x2 = end[0]
        y2 = end[1]

        #x1, y1 = self.convert_coord(x1, y1)
        #x2, y2 = self.convert_coord(x2, y2)

        if x1 > x2:
            x1, x2 = x2, x1
        if y1 > y2:
            y1, y2 = y2, y1

        cropped = self.image[y1:y2, x1:x2]

        if button == 'l':
            #self.image = cropped
            tmin = int(numpy.min(cropped))
            tmax = int(numpy.max(cropped))

            self.set_tuning(tmin, tmax)
        else:
            self.image = cropped
            self.render_image()

    def on_palette(self, evt):
        self.palette_idx = self.palette.GetSelection()
        self.render_image()

    def on_open(self, evt):
        dialog = wx.FileDialog(self, "Choose file",
                               wildcard="File IRG (*.irg)|*.irg",
                               style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST)
        if dialog.ShowModal() == wx.ID_OK:
            path = dialog.GetPath()
            print("Loading", path)
            self.load_image(path)

    def set_tuning(self, tmin, tmax):
        self.min_slider.set_value(tmin)
        self.max_slider.set_value(tmax)
        self.min_temp = tmin
        self.max_temp = tmax
        self.render_image()

    def on_auto(self, evt):
        self.set_tuning(self.img_min_temp, self.img_max_temp)

    def load_image(self, path):
        coarse, fine, vis = infiray_irg.load(Path(path).read_bytes())
        self.image = fine
        self.orig_image = fine
        self.min_temp = int(numpy.min(self.image))
        self.max_temp = int(numpy.max(self.image))
        self.img_max_temp = self.max_temp
        self.img_min_temp = self.min_temp
        self.min_slider.set_value(self.min_temp)
        self.max_slider.set_value(self.max_temp)

        self.render_image()
        height, width = self.image.shape[:2]
        self.cv_image.SetMinClientSize((width, height))
        #print('min',self.main_sizer.GetMinSize())
        #self.main_sizer.Fit(self)
        self.Fit()

    def on_sharpen(self, evt):
        self.sharpen = self.sharpen_button.GetValue()
        self.render_image()

    def on_clahe(self, evt):
        self.clahe = self.clahe_button.GetValue()
        self.render_image()

    def render_image(self):
        if self.image is None:
            return
        #fine = cv2.imread("topdon.jpg")
        image = self.image
        kernel = numpy.array([[0, -1, 0], [-1, 5, -1], [0, -1, 0]])

        if self.sharpen:
            sharpened_image = cv2.GaussianBlur(image, (5, 5), 3);
            cv2.addWeighted(image, 1.5, sharpened_image, -0.5, 0, sharpened_image);
            image = sharpened_image
            #sharpened_image = cv2.filter2D(image, -1, kernel)
            #image = sharpened_image


        if (self.max_temp <= self.min_temp):
            self.max_temp = self.min_temp + 1

        image = (image - self.min_temp) / (self.max_temp - self.min_temp)*255.0
        image = image.clip(0, 255)

        image = image.astype(numpy.uint8)
        if self.clahe:
            clahe = cv2.createCLAHE(clipLimit=4.0, tileGridSize=(4,4))
            image = clahe.apply(image)

        if self.palette_idx == 0:
            image = cv2.applyColorMap(image, cv2.COLORMAP_INFERNO)
        elif self.palette_idx == 1:
            image = cv2.applyColorMap(image, cv2.COLORMAP_JET)

        self.cv_image.update_image(image)

    def on_slider(self, evt):
        self.min_temp = self.min_slider.get_value()
        self.max_temp = self.max_slider.get_value()
        self.render_image()

class CvImage(wx.Panel):
    def __init__(self, parent, image=None):
        wx.Panel.__init__(self, parent, wx.ID_ANY)

        self.parent = parent
        self.bmp = None
        self.image = None
        self.selecting = False
        if image:
            self.update_image(image)
        self.Bind(wx.EVT_PAINT, self.OnPaint)
        self.Bind(wx.EVT_SIZE, self.OnSize)
        self.Bind(wx.EVT_LEFT_UP, self.on_mouse_down)
        self.Bind(wx.EVT_RIGHT_UP, self.on_mouse_down)
        self.Bind(wx.EVT_MOTION, self.on_mouse_move)

    def OnSize(self, evt):
        #print('size', evt.Size)
        evt.Skip()
        self._update_image()

    def OnPaint(self, evt):
        evt.Skip()
        dc = wx.BufferedPaintDC(self)

        # gray background
        gray_color = wx.Colour(200, 200, 200)
        dc.SetBrush(wx.Brush(gray_color))
        dc.SetPen(wx.Pen(gray_color))
        size = self.GetSize()
        dc.DrawRectangle(0, 0, size.width, size.height)

        if self.image is not None:
            dc.DrawBitmap(self.bmp, 0, 0)
        if self.selecting:
            fill_color = wx.Colour(255, 255, 255, alpha=128)  # rosso semi-trasparente
            dc.SetBrush(wx.Brush(fill_color))
            dc.SetPen(wx.Pen('black', 2))
            w = self.sel_end[0] - self.sel_start[0]
            h = self.sel_end[1] - self.sel_start[1]
            dc.DrawRectangle(*self.sel_start, w, h)

    def convert_coord(self, x, y):
        height, width = self.image.shape[:2]
        h_scale = self.actual_size[1] / height
        w_scale = self.actual_size[0] / width

        x = int(x/w_scale)
        y = int(y/h_scale)

        return x, y

    def on_mouse_move(self, evt):
        if self.image is not None:
            wx.QueueEvent(self, EventMove(self.GetId(),
                                          attr1=self.convert_coord(*evt.GetPosition())))
        if self.selecting:
            self.sel_end = evt.GetPosition()
            self.Refresh()

    def on_mouse_down(self, evt):
        if self.selecting:
            self.selecting = False
            if self.image is not None:
                self.sel_end = evt.GetPosition()
                start = self.convert_coord(*self.sel_start)
                end = self.convert_coord(*self.sel_end)
                wx.QueueEvent(self, EventSelect(self.GetId(),attr1=(start,end), attr2=self.button))
        else:
            self.sel_start = evt.GetPosition()
            self.sel_end = self.sel_start
            self.button = 'l' if evt.EventType == wx.EVT_LEFT_UP.typeId else 'r'
            self.selecting = True
        self.Refresh()

    def update_image(self, image):
        self.image = image
        self._update_image()
        self.Refresh()
        self.Update()

    def _update_image(self):
        if self.image is not None:
            w,h = self.GetClientSize()
            if w < 1 or h < 1:
                return
            image = cv2.resize(self.image, self.GetClientSize())
            height, width = image.shape[:2]
            self.actual_size = (width, height)
            image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            self.bmp = wx.Bitmap.FromBuffer(width, height, image)


#capture = cv2.VideoCapture(0)

app = wx.App(False)
#frame = wx.Frame(None,-1,'HGA Count',size=(400, 400))
#panel = MainWindow(frame)
#frame.Show()
w = MainWindow()
app.MainLoop()
