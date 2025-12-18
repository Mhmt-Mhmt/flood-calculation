import os
import sys

import pandas as pd
from PySide6.QtCharts import QChart, QChartView, QLineSeries, QValueAxis
from PySide6.QtCore import Qt, QEvent, QTimer
from PySide6.QtGui import QIcon, QPainter, QDoubleValidator, QPen, QFont, QImage
from PySide6.QtWidgets import QApplication, QMainWindow, QPushButton, QVBoxLayout, QWidget, QLineEdit, QHBoxLayout, \
    QGridLayout, QLabel, QComboBox, QGroupBox, QFileDialog, QMessageBox, QTableWidget, QSizePolicy, QSplitter, \
    QHeaderView, QTableWidgetItem, QStyle, QDialog

from algorithms.algorithm_final_new_discharge import read_data, flood_routing, GlobalVar
from tools.hydro_template import HydroTemplateManager
from tools.file_handler import FileHandler


class FloodGUI(QMainWindow):
    def __init__(self):
        super().__init__()
        self.init_basic_ui()  # 初始化界面
        self.menu_ui()  # 文件选择界面
        self.input_params_ui()  # 输入参数界面
        self.btn_ui()  # 开始计算按钮界面
        self.display_results_ui()  # 结果展示界面

        # 初始化模板管理器
        self.template_manager = HydroTemplateManager()
        self.file_type_map = {
            'storage': None,  # 水位库容文件路径
            'discharge': None,  # 水位下泄文件路径
            'hydrograph': None  # 洪水过程文件路径
        }

    def init_basic_ui(self):
        self.gv = GlobalVar()

        self.setWindowTitle("调洪程序")
        self.resize(1000, 750)
        self.setMinimumSize(800, 550)
        self.setMaximumSize(1400, 950)

        self.main_widget = QWidget()
        self.setCentralWidget(self.main_widget)
        self.main_layout = QVBoxLayout(self.main_widget)
        self.main_layout.setContentsMargins(15, 15, 15, 15)  # 布局与父控件的外边距
        self.main_layout.setSpacing(8)  # 布局与内控件/子布局的间距

    def menu_ui(self):
        style = QApplication.style()
        # 1. 菜单栏基础设置
        self.menubar = self.menuBar()
        self.menubar.setNativeMenuBar(False)
        # 2. 文件菜单（核心操作）
        self.file_menu = self.menubar.addMenu("文件(&F)")  # &F：Alt+F 快捷键唤起菜单

        # 选择文件夹：Ctrl+O 快捷键，加图标（可选）
        self.dir_select_action = self.file_menu.addAction(style.standardIcon(QStyle.StandardPixmap.SP_DirIcon),
                                                          "选择文件夹(&O)")
        self.dir_select_action.setShortcut("Alt+Q")  # 全局快捷键
        self.dir_select_action.triggered.connect(self.select_directory)
        self.file_menu.addSeparator()
        # 输入文件模板：alt+1 快捷键，加图标（可选）
        self.template_action = self.file_menu.addAction(
            style.standardIcon(QStyle.StandardPixmap.SP_FileDialogContentsView), "输入文件模板(&T)")
        self.template_action.setShortcut("Alt+1")
        self.template_action.triggered.connect(self.open_template_folder)

        # 分隔线：区分“打开”和“保存”
        self.file_menu.addSeparator()

        # 保存结果：Ctrl+S，初始禁用（未计算前不可用）
        self.save_table_action = self.file_menu.addAction(style.standardIcon(QStyle.StandardPixmap.SP_DialogSaveButton),
                                                          "保存表格(&T)")
        self.save_table_action.setShortcut("Alt+W")
        self.save_table_action.triggered.connect(self.save_table)
        self.save_table_action.setEnabled(False)  # 初始禁用

        # 保存图表：Ctrl+Shift+S
        self.save_chart_action = self.file_menu.addAction(
            style.standardIcon(QStyle.StandardPixmap.SP_FileDialogContentsView), "保存图表(&C)")
        self.save_chart_action.setShortcut("Alt+E")
        self.save_chart_action.triggered.connect(self.save_chart)
        self.save_chart_action.setEnabled(False)  # 初始禁用

        # 设置菜单
        self.setting_menu = self.menubar.addMenu("设置(&S)")
        self.curve_change_checkbox = self.setting_menu.addAction("更换泄量曲线")
        self.curve_change_checkbox.setCheckable(True)  # 设置为可勾选
        self.curve_change_checkbox.setChecked(False)  # 初始不勾选

        self.curve_change_checkbox.triggered.connect(self.curve_change_checkbox_clicked)
        # 泄量曲线更换设置
        self.curve_change_action = self.setting_menu.addAction("泄量曲线更换设置(&C)")
        # 勾选了才让使用
        self.curve_change_action.setEnabled(self.curve_change_checkbox.isChecked())
        self.curve_change_action.triggered.connect(self.curve_change_setting)
        # 时间步长设置

        # 3. 帮助菜单
        self.help_menu = self.menubar.addMenu("帮助(&H)")
        # 输入文件说明
        self.file_help_action = self.help_menu.addAction(
            style.standardIcon(QStyle.StandardPixmap.SP_MessageBoxQuestion),
            "输入文件说明(&I)")
        self.file_help_action.setShortcut("Alt+H")
        self.file_help_action.triggered.connect(self.show_file_specification)

        self.help_menu.addSeparator()
        # 关于
        self.about_action = self.help_menu.addAction(style.standardIcon(QStyle.StandardPixmap.SP_FileDialogInfoView),
                                                     "关于(&A)")
        self.about_action.triggered.connect(self.show_about)

    def show_file_specification(self):
        """显示输入文件格式说明和模板使用指南（优化格式后）"""
        file_spec = """
        <center><h2>输入文件格式说明</h2></center>
        <p>系统需要以下三种Excel文件（.xlsx/.xls），可通过"文件->输入文件模板"生成标准模板：</p>

        <b>1. 水位库容文件</b>
        <ul>
            <li><b>必须包含列：</b>["水位", "库容"]</li>
            <li><b>数据要求：</b>
                <ul>
                    <li>水位：数值型，单位为米(m)</li>
                    <li>库容：数值型，单位为万立方米(万m³)</li>
                    <li>数据需按水位升序排列</li>
                </ul>
            </li>
        </ul>

        <b>2. 水位下泄文件</b>
        <ul>
            <li><b>必须包含列：</b>["水位", "QK", "QK1", "QK2"]</li>
            <li><b>数据要求：</b>
                <ul>
                    <li>水位：数值型，单位为米(m)</li>
                    <li>QK/QK1/QK2：数值型，单位为立方米每秒(m³/s)</li>
                    <li>表示不同工况下的水位-下泄流量关系</li>
                </ul>
            </li>
        </ul>

        <b>3. 洪水过程文件</b>
        <ul>
            <li><b>必须包含列：</b>["时间", "入库流量"]</li>
            <li><b>数据要求：</b>
                <ul>
                    <li>时间：数值型，单位为小时(h)</li>
                    <li>入库流量：数值型，单位为立方米每秒(m³/s)</li>
                    <li>时间需按顺序连续排列</li>
                </ul>
            </li>
        </ul>

        <center><h2>模板文件使用指南</h2></center>
        <ol>
            <li>点击"文件->输入文件模板(Alt+1)"自动生成标准模板</li>
            <li>模板会保存在程序当前目录的"模板文件夹"中</li>
            <li>按照模板中的列名和格式填写数据，<font color="red"><b>请勿修改列名</b></font></li>
            <li>填写完成后，通过"文件->选择文件夹(Alt+Q)"选择文件所在目录</li>
        </ol>
        """
        QMessageBox.information(
            self,
            "输入文件说明",
            file_spec,
            QMessageBox.StandardButton.Ok
        )

    def show_about(self):
        about_text = """
         <h3>调洪程序 v1.0</h3>
        <p>基于PySide6开发的水库调洪计算工具</p>
        <p>公司：山西设计院水战略规划院</p>

        <h4>快捷键参考</h4>
        <ul>
            <li>Alt+Q：选择数据文件夹</li>
            <li>Alt+1：生成输入文件模板</li>
            <li>Alt+W：保存计算结果表格</li>
            <li>Alt+E：保存计算结果图表</li>
            <li>Alt+H：查看输入文件说明</li>
            <li>Alt+A：查看关于信息</li>
        </ul>
        """
        QMessageBox.information(
            self,
            "关于",
            about_text,
            QMessageBox.StandardButton.Ok
        )

    def input_params_ui(self):
        self.input_data_group = QGroupBox()
        self.input_dats_layout = QGridLayout(self.input_data_group)  # 把布局绑定给groupBox
        self.input_dats_layout.setContentsMargins(10, 10, 10, 10)  # 布局与父控件的外边距
        self.input_dats_layout.setSpacing(5)  # 布局与内控件/子布局的间距

        self.label_storage = QLabel("水位库容数据：")
        self.cbx_storage = QComboBox()
        # 横向为随列拉伸，纵向为固定
        self.cbx_storage.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        self.label_discharg = QLabel("水位下泄数据：")
        self.cbx_discharg = QComboBox()
        self.cbx_discharg.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        self.label_hydrograph = QLabel("洪水过程数据：")
        self.cbx_hydrograph = QComboBox()
        self.cbx_hydrograph.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        self.input_dats_layout.addWidget(self.label_storage, 0, 0)
        self.input_dats_layout.addWidget(self.cbx_storage, 0, 1)
        self.input_dats_layout.addWidget(self.label_discharg, 0, 2)
        self.input_dats_layout.addWidget(self.cbx_discharg, 0, 3)
        self.input_dats_layout.addWidget(self.label_hydrograph, 0, 4)
        self.input_dats_layout.addWidget(self.cbx_hydrograph, 0, 5)

        self.cbx_storage.currentIndexChanged.connect(self.on_sk_sheet_changed)
        self.cbx_discharg.currentIndexChanged.connect(self.on_sx_sheet_changed)
        self.cbx_hydrograph.currentIndexChanged.connect(self.on_hg_sheet_changed)

        # 自适应拉伸
        for col in [1, 3, 5]:
            self.input_dats_layout.setColumnStretch(col, 1)

        self.label_Z_L = QLabel("汛限水位：")
        self.edit_Z_L = self.create_positive_double_line_edit(self.gv.Z_L, decimals=2)

        self.label_Z_H = QLabel("防洪高水位：")
        self.edit_Z_H = self.create_positive_double_line_edit(self.gv.Z_H, decimals=2)

        self.label_fd_dis = QLabel("限泄流量：")
        self.edit_fd_dis = self.create_positive_double_line_edit(self.gv.fd_dis, decimals=2)

        self.input_dats_layout.addWidget(self.label_Z_L, 1, 0)
        self.input_dats_layout.addWidget(self.edit_Z_L, 1, 1)
        self.input_dats_layout.addWidget(self.label_Z_H, 1, 2)
        self.input_dats_layout.addWidget(self.edit_Z_H, 1, 3)
        self.input_dats_layout.addWidget(self.label_fd_dis, 1, 4)
        self.input_dats_layout.addWidget(self.edit_fd_dis, 1, 5)

        self.main_layout.addWidget(self.input_data_group)  # 把groupBox加入到主界面,不用把布局加入到主界面

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.FocusIn:
            if isinstance(obj, QLineEdit):
                # 延迟执行 selectAll，确保在所有内部焦点处理完成后执行
                QTimer.singleShot(0, obj.selectAll)
        return super().eventFilter(obj, event)

    def create_positive_double_line_edit(self, default_value: float, decimals: int = 3) -> QLineEdit:
        """
        创建一个只能输入正数、带小数位限制、非空、获取焦点自动全选的 QLineEdit。

        :param default_value: 初始值（必须 > 0）
        :param decimals: 小数位数（默认 3）
        :return: 配置好的 QLineEdit 实例
        """
        if default_value <= 0:
            raise ValueError("默认值必须为正数")

        le = QLineEdit()
        # 设置验证器：只允许正数，标准格式（禁用科学计数法），指定小数位
        validator = QDoubleValidator()
        validator.setRange(0.001, 99999.0, decimals)  # 下限设为极小正数（避免0），上限按需调整
        validator.setNotation(QDoubleValidator.Notation.StandardNotation)
        le.setValidator(validator)

        # 设置初始值（字符串形式）
        le.setText(f"{default_value:.{decimals}f}".rstrip('0').rstrip('.') or f"{default_value:.{decimals}f}")

        # 安装事件过滤器以实现“获取焦点时全选”
        le.installEventFilter(self)

        return le

    # --- 安全读取方法：确保非空且有效 ---
    def get_validated_float(self, line_edit: QLineEdit, fallback: float) -> float:
        """
        从 QLineEdit 安全读取浮点数，若为空或无效则弹窗警告并恢复默认值。

        :param line_edit: 要读取的 QLineEdit
        :param fallback: 默认回退值（必须 > 0）
        :return: 有效的正浮点数
        """
        text = line_edit.text().strip()
        if not text:
            QMessageBox.warning(self, "输入错误", "输入框不能为空，请输入一个正数。")
            line_edit.setText(str(fallback))
            return fallback

        try:
            value = float(text)
            if value <= 0:
                raise ValueError("值必须大于 0")
            return value
        except (ValueError, TypeError):
            QMessageBox.warning(self, "输入错误", f"无效输入：'{text}'\n请输入一个正数。")
            line_edit.setText(str(fallback))
            return fallback

    def btn_ui(self):
        self.btn_calc = QPushButton("开始计算")
        self.btn_calc.clicked.connect(self.start_calc)
        self.btn_calc.setFixedSize(120, 36)
        self.btn_calc.setStyleSheet("QPushButton{background-color: #4CAF50;color: white;border-radius: 5px;}"
                                    "QPushButton:hover{background-color: #3e8e41;}")

        self.btn_calc_layout = QHBoxLayout()
        self.btn_calc_layout.addWidget(self.btn_calc)
        self.main_layout.addLayout(self.btn_calc_layout)

    def display_results_ui(self):
        self.display_results_group = QGroupBox()
        self.display_results_layout = QVBoxLayout(self.display_results_group)
        self.display_results_layout.setContentsMargins(10, 10, 10, 10)  # 布局与父控件的外边距
        self.display_results_layout.setSpacing(10)

        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.splitter.setStyleSheet("QSplitter::handle { background-color: #cccccc; }")
        # 设置分割器初始分割比例（图表占宽度的60%，表格占40%） 获取宽度
        self.splitter.setSizes([450, 550])
        self.table_widget_ui()
        self.chart_widget_ui()
        self.display_results_params_ui()
        self.splitter.addWidget(self.table_container)
        self.splitter.addWidget(self.chart_view)
        self.display_results_layout.addLayout(self.display_results_params_layout)
        self.display_results_layout.addWidget(self.splitter)
        self.main_layout.addWidget(self.display_results_group, 1)  # 把groupBox加入到主界面,不用把布局加入到主界面

    def display_results_params_ui(self):
        '''显示计算完后的几个结果参数'''
        self.label_max_Z_H = QLabel("最高洪水位：--")
        self.label_max_Q_out = QLabel("最大出库流量：--")
        self.label_max_V = QLabel("最大库容：--")
        self.label_detention_V = QLabel("滞洪库容：--")

        self.display_results_params_layout = QGridLayout()
        self.display_results_params_layout.addWidget(self.label_max_Z_H, 0, 0)
        self.display_results_params_layout.addWidget(self.label_max_Q_out, 0, 1)
        self.display_results_params_layout.addWidget(self.label_max_V, 0, 2)
        self.display_results_params_layout.addWidget(self.label_detention_V, 0, 3)

    def table_widget_ui(self):
        self.table_widget = QTableWidget()
        self.table_widget.setMinimumWidth(300)
        self.table_container = QWidget()
        self.table_layout = QVBoxLayout(self.table_container)
        self.table_layout.addWidget(QLabel("调洪计算结果表格"), 0, Qt.AlignmentFlag.AlignCenter)
        self.table_layout.addWidget(self.table_widget)
        self.table_widget.setColumnCount(5)
        header = ["时间(h)", "入库流量(m³/s)", "出库流量(m³/s)", "水位(m)", "库容(万m³)"]
        self.table_widget.setHorizontalHeaderLabels(header)
        self.table_widget.setRowCount(15)

        header = self.table_widget.horizontalHeader()
        # header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        # 设置最小列宽防止太窄
        for i in range(5):
            header.setMinimumSectionSize(80)  # 至少 80 像素
        # 不可编辑
        self.table_widget.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)

    def adjust_table_columns_width(self):
        total_width = self.table_widget.viewport().width()
        columns_count = self.table_widget.columnCount()
        if columns_count > 0:
            avg_column_width = total_width // columns_count
            for i in range(columns_count):
                self.table_widget.setColumnWidth(i, avg_column_width)

    def chart_widget_ui(self):
        self.chart_layout = QHBoxLayout()
        self.chart = QChart()
        self.chart.setMinimumWidth(300)
        self.chart.setTitle("调洪计算结果图表")

        # 优化标题样式
        title_font = QFont()
        title_font.setBold(True)
        title_font.setPointSize(14)
        self.chart.setTitleFont(title_font)

        # 设置主题并优化外观
        self.chart.setTheme(QChart.ChartTheme.ChartThemeLight)  # 现代主题
        self.chart.setBackgroundRoundness(8)  # 圆角背景
        self.chart.setAnimationOptions(QChart.AnimationOption.SeriesAnimations)  # 启用系列动画

        # 创建数据系列并优化样式（仅保留流量系列）
        self.series_in = QLineSeries()
        self.series_out = QLineSeries()

        # 入库流量线：蓝色实线，较粗
        in_pen = QPen(Qt.GlobalColor.blue, 2)
        self.series_in.setPen(in_pen)
        self.series_in.setName("入库流量")

        # 出库流量线：绿色虚线
        out_pen = QPen(Qt.GlobalColor.green, 2, Qt.PenStyle.DashLine)
        self.series_out.setPen(out_pen)
        self.series_out.setName("出库流量")

        self.chart.addSeries(self.series_in)
        self.chart.addSeries(self.series_out)

        # 创建坐标轴（仅保留时间轴和流量轴）
        self.axis_x = QValueAxis()
        self.axis_x.setTitleText("时间 (h)")
        self.axis_x.setLabelFormat("%.1f")
        self.axis_x.setGridLineVisible(True)
        self.axis_x.setGridLineColor(Qt.GlobalColor.lightGray)

        self.axis_y_flow = QValueAxis()
        self.axis_y_flow.setTitleText("流量 (m³/s)")
        self.axis_y_flow.setLabelFormat("%.0f")
        self.axis_y_flow.setGridLineVisible(True)
        self.axis_y_flow.setGridLineColor(Qt.GlobalColor.lightGray)

        # 添加并关联坐标轴
        self.chart.addAxis(self.axis_x, Qt.AlignmentFlag.AlignBottom)
        self.chart.addAxis(self.axis_y_flow, Qt.AlignmentFlag.AlignLeft)

        self.series_in.attachAxis(self.axis_x)
        self.series_in.attachAxis(self.axis_y_flow)
        self.series_out.attachAxis(self.axis_x)
        self.series_out.attachAxis(self.axis_y_flow)

        # 优化图例
        legend = self.chart.legend()
        legend.setVisible(True)
        legend.setAlignment(Qt.AlignmentFlag.AlignBottom)
        legend.setFont(QFont("SimHei", 10))  # 确保中文显示

        # 创建图表视图并启用交互
        self.chart_view = QChartView(self.chart)
        self.chart_view.setRenderHint(QPainter.RenderHint.Antialiasing)
        # 启用缩放和平移
        self.chart_view.setRubberBand(QChartView.RubberBand.RectangleRubberBand)
        self.chart_view.setInteractive(True)

        self.chart_layout.addWidget(self.chart_view)

    def select_directory(self):
        directory = QFileDialog.getExistingDirectory(self, "选择文件夹", "../../Files/")
        if not directory:
            return

        # 断开信号避免触发不必要的读取
        self.cbx_storage.currentIndexChanged.disconnect(self.on_sk_sheet_changed)
        self.cbx_discharg.currentIndexChanged.disconnect(self.on_sx_sheet_changed)
        self.cbx_hydrograph.currentIndexChanged.disconnect(self.on_hg_sheet_changed)

        # 初始化变量
        self.file_type_map = {k: None for k in ['storage', 'discharge', 'hydrograph']}
        self.cbx_storage.clear()
        self.cbx_discharg.clear()
        self.cbx_hydrograph.clear()

        # 查找所有Excel文件
        excel_files = [
            os.path.join(directory, f)
            for f in os.listdir(directory)
            if f.endswith(('.xlsx', '.xls')) and not f.startswith('~$')
        ]

        if not excel_files:
            QMessageBox.warning(self, "警告", "未找到Excel文件！")
            return

        # 识别文件类型并填充下拉框（调用FileHandler）
        for file_path in excel_files:
            file_type = FileHandler.identify_file_type(file_path)
            if not file_type:
                continue

            # 记录文件路径并加载工作表
            self.file_type_map[file_type] = file_path
            sheets = FileHandler.get_excel_sheets(file_path)
            if file_type == 'storage':
                self.cbx_storage.addItems(sheets)
            elif file_type == 'discharge':
                self.cbx_discharg.addItems(sheets)
            elif file_type == 'hydrograph':
                self.cbx_hydrograph.addItems(sheets)

        # 检查缺失文件
        missing = [k for k, v in self.file_type_map.items() if v is None]
        if missing:
            missing_names = {'storage': '水位库容', 'discharge': '水位下泄', 'hydrograph': '洪水过程'}
            QMessageBox.warning(self, "警告", f"缺少文件：{', '.join([missing_names[k] for k in missing])}")
            return

        # 恢复信号连接并初始读取
        self.gv.input_files_paths = list(self.file_type_map.values())
        self.cbx_storage.currentIndexChanged.connect(self.on_sk_sheet_changed)
        self.cbx_discharg.currentIndexChanged.connect(self.on_sx_sheet_changed)
        self.cbx_hydrograph.currentIndexChanged.connect(self.on_hg_sheet_changed)
        self.read_selected_sheets()
        QMessageBox.information(self, "成功", "数据文件加载完成！")

    # 添加读取选中工作表的方法
    def read_selected_sheets(self):
        """读取下拉框选中的工作表数据"""
        if None in self.file_type_map.values():
            return

        try:
            # 获取选中的工作表名称
            selected_sheets = {
                'storage': self.cbx_storage.currentText(),
                'discharge': self.cbx_discharg.currentText(),
                'hydrograph': self.cbx_hydrograph.currentText()
            }

            # 读取选中工作表的数据
            read_data(self.gv, selected_sheets)

            # 更新状态
            self.statusBar().showMessage(f"已读取选中的工作表: {selected_sheets}")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"读取工作表数据失败：{str(e)}")

    def on_sk_sheet_changed(self, index):
        """水位库容工作表变化时的处理"""
        self.read_selected_sheets()

    def on_sx_sheet_changed(self, index):
        """水位下泄工作表变化时的处理"""
        self.read_selected_sheets()

    def on_hg_sheet_changed(self, index):
        """洪水过程工作表变化时的处理"""
        self.read_selected_sheets()

    def open_template_folder(self):
        """打开模板文件夹"""
        template_folder_path, result = self.template_manager.create_hydro_template()
        print(f'result: {result}')
        if template_folder_path is None:
            # 区分是文件占用还是创建出错
            if isinstance(result, list):
                # 文件被占用
                warn_text = f"以下模板文件正在被占用，无法创建：\n{chr(10).join(result)}\n请先关闭后重试！"
                QMessageBox.warning(self, "文件占用警告", warn_text)
            else:
                # 创建出错
                QMessageBox.critical(self, "创建失败", f"模板创建出错：{result}")
            return
        # 3. 打开模板文件
        open_result = self.template_manager.open_by_default_software(result)
        if open_result != "success":
            QMessageBox.warning(self, "打开失败", f"模板文件打开出错：{open_result}")
        else:
            self.statusBar().showMessage(f"模板已创建并打开：{template_folder_path}")

    def start_calc(self):
        if not self.gv.input_files_paths:
            QMessageBox.warning(self, "警告", "请先选择数据文件！")
            return
        try:
            self.gv.Z_L = self.get_validated_float(self.edit_Z_L, self.gv.Z_L)
            self.gv.Z_H = self.get_validated_float(self.edit_Z_H, self.gv.Z_H)
            self.gv.fd_dis = self.get_validated_float(self.edit_fd_dis, self.gv.fd_dis)
            if self.gv.Z_L >= self.gv.Z_H:
                QMessageBox.warning(self, "参数错误", "汛限水位必须小于防洪水位！")
                return
            required_arrays = [
                ("时间序列 T1", self.gv.T1),
                ("入库流量 Q1", self.gv.Q1),
                ("水位库容 Z", self.gv.storage_Z),
                ("水位库容 V", self.gv.storage_V),
                ("下泄数据 Z", self.gv.discharge_Z),
                ("下泄流量 Q", self.gv.discharge_Q)
            ]
            for name, arr in required_arrays:
                if len(arr) == 0:
                    raise ValueError(f"计算失败：{name} 为空（未读取到数据）")
            if len(self.gv.T1) != len(self.gv.Q1):
                raise ValueError(f"时间序列与入库流量长度不匹配（{len(self.gv.T1)} vs {len(self.gv.Q1)}）")
            self.statusBar().showMessage("计算中，请稍候...")
            self.btn_calc.setEnabled(False)  # 计算过程中禁用计算按钮
            calc_result = flood_routing(self.gv)
            self.statusBar().showMessage("计算完成！")
            self.btn_calc.setEnabled(True)  # 计算完成后启用计算按钮
            self.save_table_action.setEnabled(True)
            self.save_chart_action.setEnabled(True)

            max_Z = max(result.Z for result in calc_result)
            self.label_max_Z_H.setText(f"最高洪水位：{max_Z:.2f} m")
            max_Q_out = max(result.Q_out_curr for result in calc_result)
            self.label_max_Q_out.setText(f"最大出库流量：{max_Q_out:.2f} m³/s")
            max_V = max(result.V for result in calc_result)
            self.label_max_V.setText(f"最大库容：{max_V:.2f} 万m³")
            detention_V = max_V - self.gv.Z_to_V(self.gv.Z_L)
            self.label_detention_V.setText(f"滞洪库容：{detention_V:.2f} 万m³")

            # 提取每个对象的属性
            output_result = zip(
                (round(float(r.time), 2) for r in calc_result),
                (round(float(r.Q_in_curr), 2) for r in calc_result),
                (round(float(r.Q_out_curr), 2) for r in calc_result),
                (round(float(r.Z), 2) for r in calc_result),
                (round(float(r.V), 2) for r in calc_result)
            )
            self.df_output_result = pd.DataFrame(
                output_result,
                columns=['时间(h)', '入库流量(m³/s)', '出库流量(m³/s)', '水位(m)', '库容(万m³)']
            ).round(2)
            # print(f'df_output_result:\n{self.df_output_result}')
            print("ready to update table and chart")
            self.update_table(self.df_output_result)  # 更新表格
            self.update_chart(self.df_output_result)  # 更新图表

            self.btn_calc.setEnabled(True)

        except Exception as e:
                QMessageBox.critical(self, "错误", f"计算失败：{str(e)}")
                return
        finally:
            self.btn_calc.setEnabled(True) # 无论怎么样，计算完成后都启用计算按钮

    def update_table(self, df):
        self.table_widget.setRowCount(len(df))
        print(f"update table with {len(df)} rows")
        for row_idx, row in df.iterrows():
            for col_idx, value in enumerate(row):
                # 在表格显示时格式化保留两位小数
                item = QTableWidgetItem("{:.2f}".format(value))
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table_widget.setItem(row_idx, col_idx, item)

    def update_chart(self, df):
        # 清空旧数据
        self.series_in.clear()
        self.series_out.clear()

        if df.empty:
            return

        # 添加新数据（仅处理流量相关）
        for _, row in df.iterrows():
            t = row['时间(h)']
            q_in = row['入库流量(m³/s)']
            q_out = row['出库流量(m³/s)']
            self.series_in.append(t, q_in)
            self.series_out.append(t, q_out)

        # 智能调整坐标轴范围
        t_min, t_max = df['时间(h)'].min(), df['时间(h)'].max()
        # t_margin = (t_max - t_min) * 0.05 if t_max > t_min else 1.0
        # self.axis_x.setRange(t_min - t_margin, t_max + t_margin)
        self.axis_x.setRange(t_min, t_max)


        # 流量轴范围
        q_max = max(df['入库流量(m³/s)'].max(), df['出库流量(m³/s)'].max())
        q_margin = q_max * 0.1 if q_max > 0 else 10.0
        self.axis_y_flow.setRange(0, q_max + q_margin)

    def save_table(self):
        file_path, _ = QFileDialog.getSaveFileName(self, "保存文件", f"{self.gv.output_file_name}表格",
                                                   "Excel文件 (*.xlsx)")
        if not file_path:
            return
        try:
            self.df_output_result.to_excel(file_path, index=False)
            self.statusBar().showMessage(f"已保存结果表格到 {file_path}")
            QMessageBox.information(self, "成功", "已成功保存结果表格！")
        except Exception as e:
            self.statusBar().showMessage(f"保存失败：{str(e)}")
            QMessageBox.critical(self, "错误", f"保存失败：{str(e)}")

    def save_chart(self):
        # 提供多种格式选择
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "保存图表",
            f"{self.gv.output_file_name}图表",
            "PNG图片 (*.png);;JPEG图片 (*.jpg);;BMP图片 (*.bmp);;SVG矢量图 (*.svg)"
        )

        if not file_path:
            return

        try:
            # 根据文件格式选择不同保存方式
            if file_path.endswith('.svg'):
                # 保存为SVG矢量图（无损缩放）
                from PySide6.QtSvg import QSvgGenerator
                generator = QSvgGenerator()
                generator.setFileName(file_path)
                generator.setSize(self.chart_view.size())
                generator.setViewBox(self.chart_view.rect())
                generator.setTitle("调洪计算结果图表")

                painter = QPainter(generator)
                self.chart_view.render(painter)
                painter.end()
            else:
                # 保存为位图，提高分辨率（2倍缩放）
                size = self.chart_view.size()
                image = QImage(size * 2, QImage.Format.Format_ARGB32)
                image.fill(Qt.GlobalColor.white)
                painter = QPainter(image)
                painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                painter.scale(2.0, 2.0)  # 缩放以提高分辨率
                self.chart_view.render(painter)
                painter.end()

                if not image.save(file_path):
                    raise IOError("无法保存图片文件")

            self.statusBar().showMessage(f"已保存结果图表到 {file_path}")
            QMessageBox.information(self, "成功", "已成功保存结果图表！")

        except Exception as e:
            self.statusBar().showMessage(f"保存失败：{str(e)}")
            QMessageBox.critical(self, "错误", f"保存失败：{str(e)}")

    def curve_change_checkbox_clicked(self):
        """曲线变化复选框点击事件:只有勾选才允许修改曲线，否则不允许"""
        print(f"curve_change_checkbox_clicked: {self.curve_change_checkbox.isChecked()}")
        if self.curve_change_checkbox.isChecked():
            self.gv.use_new_curve = True
            self.curve_change_action.setEnabled(True)
        else:
            self.gv.use_new_curve = False
            self.curve_change_action.setEnabled(False)

    def curve_change_setting(self):
        from tools.excel_preview_handler import ExcelPreview
        # 传递parent=self，使对话框与主窗口关联
        excel_preview = ExcelPreview(parent=self)
        # 以模态方式显示（阻塞主窗口，直到对话框关闭）
        result = excel_preview.exec()

        # 根据对话框返回结果判断用户是否确认选择
        if result == QDialog.DialogCode.Accepted:
            selected_data = excel_preview.get_selected_data()
            print(f"selected_data after confirm: {selected_data}")
            if selected_data:
                self.handle_selected_discharge_curve(selected_data)

                QMessageBox.information(self, "成功", "已上传新的泄量曲线！\n 并已暂存")
            else:
                QMessageBox.warning(self, "提示", "未获取到有效数据")
        else:
            QMessageBox.information(self, "提示", "已取消操作")

    def handle_selected_discharge_curve(self, data):
        """如果用户勾选“更换泄量曲线”，则"""

        try:
            # 假设数据格式为[[水位, QK, QK1, ...], ...]，转换为数值
            data = data[1:]
            numeric_data = []
            for row in data:
                # 过滤空字符串并转换为浮点数
                numeric_row = [float(cell) for cell in row if str(cell).strip()]
                # print(f"numeric_row: {numeric_row}")
                if numeric_row:
                    numeric_data.append(numeric_row)

            print(f"numeric_data: {numeric_data}")
            if not numeric_data:
                raise ValueError("没有有效数据行")
            self.gv.temp_discharge_Z = [row[0] for row in numeric_data]  # 水位列
            self.gv.temp_discharge_QK = [row[1] for row in numeric_data]  # QK列
            self.gv.temp_discharge_Q1 = [row[2] for row in numeric_data]  # QK1列
            self.gv.temp_discharge_Q2 = [row[3] for row in numeric_data]  # QK2列

            # B * QK + AKS * QK1 + QK2
            self.gv.temp_discharge_Q = [
                self.gv.B * qk + self.gv.AKS * qk1 + qk2
                for qk, qk1, qk2 in zip(self.gv.temp_discharge_QK, self.gv.temp_discharge_Q1, self.gv.temp_discharge_Q2)
            ]
            print(f"temp_discharge_Q in gui: {self.gv.temp_discharge_Q},self.discharge_Z: {self.gv.temp_discharge_Z}")
            self.gv.is_upload_new_curve = True

        except Exception as e:
            QMessageBox.critical(self, "数据处理错误", f"解析失败：{str(e)}")


if __name__ == '__main__':
    app = QApplication([])
    app.setStyle('Fusion')
    app.setPalette(app.style().standardPalette())
    if hasattr(sys, '_MEIPASS'):
        app.setWindowIcon(QIcon(os.path.join(sys._MEIPASS, 'assets/images/flood.ico')))
    else:
        app.setWindowIcon(QIcon('../assets/images/flood.ico'))

    gui = FloodGUI()
    gui.show()
    sys.exit(app.exec())