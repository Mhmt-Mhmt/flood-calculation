import logging
from typing import List, Optional, Tuple, Union
import numpy as np
import pandas as pd


class FileHandler(object):
    """文件处理工具类，负责文件类型识别、工作表读取和数据解析"""

    @staticmethod
    def get_excel_sheets(file_path: str) -> List[str]:
        """获取Excel文件中的所有工作表名称

        Args:
            file_path: Excel文件路径

        Returns:
            工作表名称列表，如果读取失败则返回空列表
        """
        try:
            excel_file = pd.ExcelFile(file_path)
            return excel_file.sheet_names
        except Exception as e:
            logging.error(f"读取Excel工作表失败（{file_path}）：{e}")
            return []

    @staticmethod
    def identify_file_type(file_path: str) -> Optional[str]:
        """识别文件类型

        Args:
            file_path: Excel文件路径

        Returns:
            文件类型字符串：'storage'、'discharge'、'hydrograph' 或 None
        """
        try:
            # 仅读取第一行列名
            df = pd.read_excel(file_path, sheet_name=0, nrows=1)
            column_names = [col.strip() for col in df.columns.tolist()]

            # 判断文件类型
            has_water_level = any('水位' in col for col in column_names)
            if has_water_level and any('库容' in col for col in column_names):
                return 'storage'  # 水位库容文件
            elif has_water_level and all(any(qk in col for col in column_names) for qk in ['QK', 'QK1', 'QK2']):
                return 'discharge'  # 水位下泄文件
            elif any('时间' in col for col in column_names) and any('入库流量' in col for col in column_names):
                return 'hydrograph'  # 洪水过程文件
            else:
                logging.warning(f"无法识别文件类型（{file_path}），列名：{column_names}")
                return None
        except Exception as e:
            logging.error(f"识别文件类型失败（{file_path}）：{e}")
            return None

    @staticmethod
    def read_storage_data(file_path: str, sheet_name: Union[str, int] = 0) -> Tuple[np.ndarray, np.ndarray]:
        """读取水位库容数据（返回水位数组和库容数组）

        Args:
            file_path: Excel文件路径
            sheet_name: 工作表名称或索引，默认为0

        Returns:
            水位数组和库容数组的元组

        Raises:
            ValueError: 如果缺少必要列
        """
        try:
            df = pd.read_excel(file_path, sheet_name=sheet_name)
            column_names = [col.strip() for col in df.columns.tolist()]

            # 查找目标列（兼容列名含空格的情况）
            water_level_col = next((col for col in column_names if '水位' in col), None)
            storage_col = next((col for col in column_names if '库容' in col), None)

            if not water_level_col or not storage_col:
                raise ValueError(f"水位库容文件缺少必要列，列名：{column_names}")

            return df[water_level_col].values, df[storage_col].values
        except Exception as e:
            logging.error(f"读取水位库容数据失败（{file_path}，工作表：{sheet_name}）：{e}")
            raise

    @staticmethod
    def read_discharge_data(
            file_path: str,
            sheet_name: Union[str, int] = 0,
            B: Optional[float] = None,
            AKS: Optional[float] = None
    ) -> Tuple[np.ndarray, np.ndarray]:
        """读取水位下泄数据（返回水位数组和总下泄流量数组）

        Args:
            file_path: Excel文件路径
            sheet_name: 工作表名称或索引，默认为0
            B: 参数B，不能为空
            AKS: 参数AKS，不能为空

        Returns:
            水位数组和下泄流量数组的元组

        Raises:
            ValueError: 如果缺少必要列或参数为空
        """
        try:
            if B is None or AKS is None:
                raise ValueError("参数B和AKS不能为空")

            df = pd.read_excel(file_path, sheet_name=sheet_name)
            column_names = [col.strip() for col in df.columns.tolist()]

            # 查找目标列
            water_level_col = next((col for col in column_names if '水位' in col), None)
            qk_col = next((col for col in column_names if 'QK' in col and 'QK1' not in col and 'QK2' not in col), None)
            qk1_col = next((col for col in column_names if 'QK1' in col), None)
            qk2_col = next((col for col in column_names if 'QK2' in col), None)

            if not all([water_level_col, qk_col, qk1_col, qk2_col]):
                raise ValueError(f"下泄数据文件缺少必要列，列名：{column_names}")

            # 计算总下泄流量
            QK = df[qk_col].values
            QK1 = df[qk1_col].values
            QK2 = df[qk2_col].values
            discharge_Q = B * QK + AKS * QK1 + QK2
            # print(f'gv.discharge_Q: {discharge_Q}')

            return df[water_level_col].values, discharge_Q
        except Exception as e:
            logging.error(f"读取下泄数据失败（{file_path}，工作表：{sheet_name}）：{e}")
            raise

    @staticmethod
    def read_hydrograph_data(
            file_path: str,
            sheet_name: Union[str, int] = 0
    ) -> Tuple[np.ndarray, np.ndarray, float]:
        """读取洪水过程数据（返回时间数组、入库流量数组和洪峰流量）

        Args:
            file_path: Excel文件路径
            sheet_name: 工作表名称或索引，默认为0

        Returns:
            时间数组、入库流量数组和洪峰流量的元组

        Raises:
            ValueError: 如果缺少必要列
        """
        try:
            df = pd.read_excel(file_path, sheet_name=sheet_name)
            column_names = [col.strip() for col in df.columns.tolist()]

            # 查找目标列
            time_col = next((col for col in column_names if '时间' in col), None)
            inflow_col = next((col for col in column_names if '入库流量' in col), None)

            if not time_col or not inflow_col:
                raise ValueError(f"洪水过程文件缺少必要列，列名：{column_names}")

            time_values = df[time_col].values
            inflow_values = df[inflow_col].values
            inflow_peak = max(inflow_values) if len(inflow_values) > 0 else 0.0

            return time_values, inflow_values, inflow_peak
        except Exception as e:
            logging.error(f"读取洪水过程数据失败（{file_path}，工作表：{sheet_name}）：{e}")
            raise

    @staticmethod
    def validate_file_exists(file_path: str) -> bool:
        """验证文件是否存在

        Args:
            file_path: 文件路径

        Returns:
            文件是否存在
        """
        import os
        return os.path.exists(file_path)

    @staticmethod
    def get_file_extension(file_path: str) -> str:
        """获取文件扩展名

        Args:
            file_path: 文件路径

        Returns:
            文件扩展名（小写）
        """
        import os
        _, ext = os.path.splitext(file_path)
        return ext.lower()

    @staticmethod
    def is_excel_file(file_path: str) -> bool:
        """检查文件是否为Excel文件

        Args:
            file_path: 文件路径

        Returns:
            是否为Excel文件
        """
        valid_extensions = ['.xlsx', '.xls', '.xlsm', '.xlsb']
        ext = FileHandler.get_file_extension(file_path)
        return ext in valid_extensions