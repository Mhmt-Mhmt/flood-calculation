
import os
import subprocess
import sys
import numpy as np
import pandas as pd

class HydroTemplateManager:
    def __init__(self):
        self.template_folder_name = '模板文件夹'
        # 模板配置（表头+默认数据）
        self.template_config = {
            '水位库容模板.xlsx': {
                'headers': ['水位(m)', '库容(万m³)'],
                'data': {
                    '水位(m)': [1062.8, 1063.3, 1063.42, 1063.8, 1064.3, 1064.8, 1065.3, 1065.8, 1066.3, 1066.8, 1067.3, 1067.8, 1068],
                    '库容(万m³)': [0, 0, 0.01, 3, 13, 32, 67, 124, 202, 300, 421, 566, 627]
                }
            },
            '水位下泄模板.xlsx': {
                'headers': ['水位(m)', 'QK(m³/s)', 'QK1(m³/s)', 'QK2(m³/s)'],
                'data': {
                    "水位(m)":[1060.8, 1061.05, 1061.3, 1061.55, 1061.8, 1062.05, 1062.3, 1062.55, 1062.8, 1063.05, 1063.3,1063.55, 1063.8, 1064.05, 1064.3, 1064.55, 1064.8, 1065.05, 1065.3, 1065.55, 1065.8, 1066.05,
               1066.3, 1066.55, 1066.8, 1067.05, 1067.3, 1067.55, 1067.8, 1068.05],
                    'QK(m³/s)': [0, 10, 29, 54, 82, 115, 150, 188, 254, 297, 339, 385, 430, 479, 526, 574, 621, 665, 707, 751, 789, 827, 862, 896, 930, 998, 1035, 1072, 1107, 1141],
                    'QK1(m³/s)': np.zeros(30).tolist(),
                    'QK2(m³/s)': np.zeros(30).tolist()
                }
            },
            '洪水过程模板.xlsx': {
                'headers': ['时间(h)', '入库流量(m³/s)'],
                'data': {
                    '时间(h)': [0, 1.33, 4.67, 5.67, 7.17, 7.67, 8, 8.17, 8.34, 9.17, 9.5, 9.75, 9.79, 9.84, 10, 10.25, 10.5, 10.67,
                                11, 11.34, 11.67, 12, 12.17, 13.17, 13.67, 14.09, 15, 15.33, 15.75, 15.84, 16.17, 16.67, 17.67, 18.67,
                                19, 19.34, 19.67, 20.67, 23.17, 24],
                    '入库流量(m³/s)': [45, 34, 55, 72, 161, 131, 201, 210, 239, 210, 296, 459, 578, 641, 664, 734, 856, 728, 675, 599, 540,
                                      512, 476, 438, 330, 281, 209, 197, 186, 174, 159, 152, 102, 103, 99, 99, 97, 79, 67, 67]
                }
            }
        }

    def _is_file_open(self, file_path):
        """检测文件是否被占用"""
        if not os.path.exists(file_path):
            return False
        try:
            with open(file_path, 'r+b') as f:
                return False
        except (PermissionError, OSError):
            return True

    def create_hydro_template(self):
        """创建模板，返回(文件夹路径, Excel路径列表)，失败返回(None, None)"""
        template_folder_path = os.path.join(os.getcwd(), self.template_folder_name)
        os.makedirs(template_folder_path, exist_ok=True)

        # 检测被占用的文件
        open_files = []
        for file_name in self.template_config.keys():
            file_path = os.path.join(template_folder_path, file_name)
            if os.path.exists(file_path) and self._is_file_open(file_path):
                open_files.append(file_name)
        if open_files:
            return None, open_files  # 返回被占用的文件列表，由GUI处理弹窗

        # 创建模板文件
        excel_paths = []
        # try:
        for file_name, config in self.template_config.items():
            excel_path = os.path.join(template_folder_path, file_name)
            df = pd.DataFrame(config['data'], columns=config['headers'])
            df.to_excel(excel_path, index=False)
            excel_paths.append(excel_path)
        return template_folder_path, excel_paths
        # except Exception as e:
        #     return None, str(e)  # 返回错误信息，由GUI处理弹窗

    def open_by_default_software(self, excel_paths):
        """打开Excel文件"""
        if not excel_paths:
            return
        for excel_path in excel_paths:
            try:
                if os.name == 'nt':
                    os.startfile(excel_path)
                elif sys.platform == 'darwin':
                    subprocess.run(['open', excel_path], check=True, capture_output=True)
                else:
                    subprocess.run(['libreoffice', excel_path], check=True, capture_output=True)
            except Exception as e:
                return str(e)  # 返回错误信息
        return "success"
