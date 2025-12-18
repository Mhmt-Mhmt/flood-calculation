import openpyxl
from PySide6.QtGui import QIcon, Qt, QColor, QBrush
from PySide6.QtWidgets import QDialog, QApplication, QVBoxLayout, QPushButton, QTableWidget, \
    QAbstractItemView, QMenu, QFileDialog, QTableWidgetItem, QMessageBox


class ExcelPreview(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("预览Excel文件")
        self.setWindowIcon(QIcon("icon.ico"))
        self.resize(800, 600)
        self.initUI()
        self.areas = []  # 存储自动识别的区域（起止列索引）
        self.selected_area_data = []  # 最终返回的区域数据（二维列表）

    def initUI(self):

        self.layout = QVBoxLayout(self)


        self.btn_open = QPushButton("打开文件")
        self.btn_open.clicked.connect(self.preview_file)
        self.layout.addWidget(self.btn_open)

        self.table = QTableWidget()
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)  # 禁止选中单元格
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)  #开启右键菜单
        self.table.customContextMenuRequested.connect(self.show_right_menu)
        self.layout.addWidget(self.table)

        # 右键菜单
        self.right_menu = QMenu(self)
        self.confirm_action = self.right_menu.addAction("选择该区域泄量数据")
        self.confirm_action.triggered.connect(self.get_target_area_data)

    def show_right_menu(self, pos):
        clic_col = self.table.columnAt(pos.x())
        if any(area['start_col'] <= clic_col <= area['end_col']  for area in self.areas):
            self.right_menu.exec(self.table.mapToGlobal(pos))

    def preview_file(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "选择Excel", "", "Excel Files (*.xlsx)")
        if not file_path:
            return

        # 读取Excel，保留原始数据（用于分区判断）
        workbook = openpyxl.load_workbook(file_path)
        sheet = workbook.active
        self.rows = sheet.max_row
        self.cols = sheet.max_column
        self.raw_data = []  # 存储原始数据，用于分区和提取
        for row in range(self.rows):
            row_data = []
            for col in range(self.cols):
                val = sheet.cell(row=row + 1, column=col + 1).value
                row_data.append(str(val) if val is not None else "")
            self.raw_data.append(row_data)
        workbook.close()


        # 表格渲染数据（修复零空值）
        self.table.setRowCount(self.rows)
        self.table.setColumnCount(self.cols)
        for row in range(self.rows):
            for col in range(self.cols):
                self.table.setItem(row, col, QTableWidgetItem(self.raw_data[row][col]))

        # 按列空格分区：整列为空则作为分区边界
        self.areas.clear()
        area_start = None
        for col in range(self.cols):
            # 判断当前列是否为空列（所有行都是空值）
            is_empty_col = all(self.raw_data[row][col] == "" for row in range(self.rows))
            if not is_empty_col and area_start is None:
                area_start = col  # 空列结束，开始新区域
            elif is_empty_col and area_start is not None:
                # 空列开始，结束当前区域，记录起止列
                self.areas.append({'start_col': area_start, 'end_col': col - 1})
                area_start = None
        # 处理最后一个区域（无尾空列时）
        if area_start is not None:
            self.areas.append({'start_col': area_start, 'end_col': self.cols - 1})

        # 区域高亮（不同区域不同背景色，区分明显）
        colors = [QColor(240, 248, 255), QColor(255, 248, 240), QColor(248, 255, 240)]  # 浅蓝、浅橙、浅绿
        for idx ,area in enumerate(self.areas):
            color = colors[idx %len(colors)]
            brush = QBrush(color)  # 设置背景色
            # 给该区域所有单元格设背景色
            for row in range(self.rows):
                for col in range(area['start_col'], area['end_col'] + 1):
                    self.table.item(row, col).setBackground(brush)

        QMessageBox.information(self, "分区完成", f"自动识别到{len(self.areas)}个泄量曲线区域，已高亮区分")






    def get_target_area_data(self):
        self.selected_area_data.clear()
        # 获取右键点击的列，定位所属区域
        click_pos = self.table.mapFromGlobal(self.right_menu.pos())
        click_col = self.table.columnAt(click_pos.x())
        target_area = next(area for area in self.areas if area['start_col'] <= click_col <= area['end_col'])

        # 提取该区域所有行数据（纯数值，无行列号）
        for row in range(self.rows):
            area_row = [self.raw_data[row][col] for col in range(target_area['start_col'], target_area['end_col'] + 1)]
            self.selected_area_data.append(area_row)

        # 提示结果
        area_rows = len(self.selected_area_data)
        area_cols = len(self.selected_area_data[0]) if area_rows > 0 else 0
        QMessageBox.information(self, "选择成功", f"已选中该区域数据，共{area_rows}行×{area_cols}列")
        self.is_confirmed = True  # 用户确认选择
        self.accept()  # 关闭对话框并返回QDialog.Accepted


    def get_selected_data(self):
        """提供外部获取选中数据的接口"""
        return self.selected_area_data if self.is_confirmed else None

if __name__ == '__main__':
    app = QApplication()
    ex = ExcelPreview()
    ex.show()
    app.exec()