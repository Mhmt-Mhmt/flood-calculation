from datetime import datetime
import numpy as np
import pandas as pd
import logging
from scipy.interpolate import interp1d

from tools.file_handler import FileHandler

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')


class GlobalVar:
    def __init__(self):
        # 输入数据变量
        self.use_equal_time_series = 0
        self.storage_Z = []  # 水位-库容数据中的水位
        self.storage_V = []  # 水位-库容数据中的库容
        self.discharge_Z = []  # 下泄数据中的水位
        self.discharge_QK = []  # 溢洪道下泄流量
        self.discharge_QK1 = []  # 泄洪洞下泄流量
        self.discharge_QK2 = []  # 底孔下泄流量
        self.discharge_Q = []  # 总下泄流量
        self.T1 = []  # 洪水过程线数据中的时间
        self.Q1 = []  # 洪水过程线数据中的入库流量

        self.is_upload_new_curve = False  # 是否上传新的泄量曲线
        self.use_new_curve = False  # 是否使用新的泄量曲线
        self.temp_discharge_Z = []  # 临时下泄数据中的水位
        self.temp_discharge_QK = []  # 临时下泄数据中的QK
        self.temp_discharge_QK1 = []  # 临时下泄数据中的QK1
        self.temp_discharge_QK2 = []  # 临时下泄数据中的QK2
        self.temp_discharge_Q = []  # 临时下泄数据中的下泄流量

        self.original_discharge_Q = []  # 原始下泄流量
        self.original_discharge_Z = []  # 原始下泄水位

        self.is_used_new_curve = False  # 是否使用了新的泄量曲线


        # 参数
        weir_width = 1  # 堰宽
        self.B = weir_width
        hole_num = 1  # 孔数
        self.AKS = hole_num
        flood_control_high_water_level = 1065  # 防洪高水位
        self.Z_H = flood_control_high_water_level
        flood_limit_water_level = 1063.42  # 汛限水位
        self.Z_L = flood_limit_water_level
        flood_discharge = 600  # 限泄流量（m³/s）
        self.fd_dis = flood_discharge
        precision_level = 0.01  # 精度
        self.PR = precision_level
        self.is_inflow_peak = False  # 有没有来到入库流量峰值
        self.inflow_peak = None  # 入库流量峰值
        self.is_overed_H = False # 水位是否超过高水位

        self.dt=0.1  # 时段间隔（小时）
        self.dt_min = 0.01  # 最小时段间隔（小时）
        self.max_iterations = 20  # 最大迭代次数
        # 计算场景调用次数
        self.j = 0  # 计算次数
        self.Z_rate = None  # 计算场景中水位变情况，反映是在涨水期还是在退水期
        self.is_first = True
        self.is_second = True
        # 绑定插值函数
        self.Z_to_V = None
        self.V_to_Z = None
        self.Z_to_Q = None
        self.T_to_Q = None
        self.Q_to_T = None

        self.input_files_paths = []

        self.refined_curr_time = None  # 精细化后的当前时间（小时）
        self.output_file_name = None  # 输出文件名
        self.is_need_same_time = False  # 是否使用相同时段
        self.target_t = None
        self.second_target_t = None

        self.Q_at_Z_L = None # 汛限水位对应的泄流能力



class FloodResult:
    """存储单个时间步的调洪计算结果"""

    def __init__(self, time, Q_in_curr,Q_in_avg, Q_out_curr,Q_out_avg, V, Z,V_change, scenario):
        self.time = time  # 时间（小时）
        self.Q_in_curr = Q_in_curr  # 入库流量（m³/s）
        self.Q_in_avg = Q_in_avg
        self.Q_out_curr = Q_out_curr
        self.Q_out_avg = Q_out_avg  # 下泄流量（m³/s）
        self.V = V  # 库容（m³）
        self.Z = Z  # 水位（m）
        self.V_change = V_change  # 库容变化量（m³）
        self.scenario = scenario  # 场景标记

    def __repr__(self):
        return (f"FloodResult(time={self.time:.5f},Q_in_curr={self.Q_in_curr:.3f},Q_in_avg={self.Q_in_avg:.3f},Q_out_curr = {self.Q_out_curr:.3f} ,Q_out_avg={self.Q_out_avg:.3f},V = {self.V:.5f},Z={self.Z:.5f}, V_change={self.V_change:.5f}, scenario={self.scenario})")

# def read_data(gv, file_paths):
#     """读取数据文件"""
#     try:
#         # 1. 读取水位-库容数据
#         df_sk = pd.read_excel(file_paths[0], sheet_name="Sheet1")
#         gv.storage_Z = df_sk['水位'].values
#         gv.storage_V = df_sk['库容'].values # 单位： 万m³
#
#         # 2. 读取水位下泄数据
#         df_sx = pd.read_excel(file_paths[1], sheet_name="Sheet1")
#         gv.discharge_Z = df_sx['水位'].values
#         gv.discharge_QK = df_sx['QK'].values
#         gv.discharge_QK1 = df_sx['QK1'].values
#         gv.discharge_QK2 = df_sx['QK2'].values
#         # 计算总下泄流量Q
#         gv.discharge_Q = np.array(
#             gv.B * gv.discharge_QK +
#             gv.AKS * gv.discharge_QK1 +
#             gv.discharge_QK2
#         )
#
#         # 3. 读取洪水过程线数据
#         df_hg = pd.read_excel(file_paths[2], sheet_name="Sheet1")
#         gv.T1 = df_hg['时间'].values
#         gv.Q1 = df_hg['入库流量'].values
#         gv.inflow_peak = max(gv.Q1)
#
#     except Exception as e:
#         logging.error(f"读取文件数据失败：{e}")
#         sys.exit(1)

def read_data(gv, sheet_names=None):
    """读取所有必要数据并写入全局变量（调用FileHandler实现）"""
    try:
        # 1. 验证文件路径
        if not gv.input_files_paths or len(gv.input_files_paths) != 3:
            raise ValueError("输入文件路径不完整，需包含3个文件")

        # 2. 识别文件类型并映射路径（避免重复识别）
        file_type_map = {}
        for file_path in gv.input_files_paths:
            file_type = FileHandler.identify_file_type(file_path)
            if file_type:
                file_type_map[file_type] = file_path

        # 3. 检查必要文件是否齐全
        required_types = ['storage', 'discharge', 'hydrograph']
        missing = [t for t in required_types if t not in file_type_map]
        if missing:
            raise ValueError(f"缺少必要文件类型：{', '.join(missing)}")

        # 4. 读取数据（使用指定工作表，默认第一个）
        sheet_names = sheet_names or {}
        storage_sheet = sheet_names.get('storage', 0)
        discharge_sheet = sheet_names.get('discharge', 0)
        hydrograph_sheet = sheet_names.get('hydrograph', 0)

        # 4.1 水位库容数据
        gv.storage_Z, gv.storage_V = FileHandler.read_storage_data(
            file_type_map['storage'], storage_sheet
        )

        # 4.2 水位下泄数据（需传入计算参数）
        gv.discharge_Z, gv.discharge_Q = FileHandler.read_discharge_data(
            file_type_map['discharge'], discharge_sheet,
            B=gv.B, AKS=gv.AKS
        )

        # 4.3 洪水过程数据
        gv.T1, gv.Q1, gv.inflow_peak = FileHandler.read_hydrograph_data(
            file_type_map['hydrograph'], hydrograph_sheet
        )

        # 5. 验证数据完整性
        if len(gv.storage_Z) == 0 or len(gv.discharge_Z) == 0 or len(gv.T1) == 0:
            raise ValueError("读取的数据为空，请检查文件内容")

        logging.info("所有数据读取成功！")

    except Exception as e:
        logging.error(f"数据读取失败：{str(e)}", exc_info=True)
        raise
def create_interpolators(gv):
    """创建各类插值函数（线性插值）"""
    # 1. 水位->库容（Z->V）：已知水位求库容
    interp_Z_to_V = interp1d(
        gv.storage_Z, gv.storage_V,
        kind='linear', bounds_error=True)

    # 2. 库容->水位（V->Z）：已知库容求水位（反插值）
    interp_V_to_Z = interp1d(
        gv.storage_V, gv.storage_Z,
        kind='linear', bounds_error=False, fill_value="extrapolate"
    )

    # 3. 水位->下泄流量（Z->Q）：已知水位求总下泄流量
    interp_Z_to_Q = interp1d(
        gv.discharge_Z, gv.discharge_Q,
        kind='linear', bounds_error=False, fill_value="extrapolate"
    )
    print(f'gv.discharge_Q---------------------------------------------- = {gv.discharge_Q}')


    # 4. 时间->入库流量（T->Q）：已知时间求入库流量
    interp_T_to_Q = interp1d(
        gv.T1, gv.Q1,
        kind='linear', bounds_error=False, fill_value=(gv.Q1[0], 0)
    )
    # 5. 入库流量->时间（Q->T）：已知入库流量求时间（反插值）
    interp_Q_to_T = interp1d(gv.Q1, gv.T1,kind='linear', bounds_error=False, fill_value=(gv.Q1[0], 0))


    gv.Z_to_V = interp_Z_to_V
    gv.V_to_Z = interp_V_to_Z
    gv.Z_to_Q = interp_Z_to_Q
    gv.T_to_Q = interp_T_to_Q
    gv.Q_to_T = interp_Q_to_T

def compute_storage(gv,prev_result, current_time,Q_in_avg, Q_out_avg):
    """计算库容变化"""
    current_dt = current_time - prev_result.time
    print(f'current_dt={current_dt}, Q_in_avg={Q_in_avg}, Q_out_avg={Q_out_avg},Q_in_avg-Q_out_avg={Q_in_avg-Q_out_avg},prev_result.V={prev_result.V}')
    V_change = current_dt * 0.36 * (Q_in_avg - Q_out_avg)
    V_calc = prev_result.V + V_change
    print(f'V_change={V_change}, V_calc={V_calc}')
    return V_calc

def get_time_series(gv):
    if gv.use_equal_time_series:
        # 生成等间隔时间序列
        start_time = gv.T1[0]
        end_time = gv.T1[-1]
        n_points = int(np.ceil((end_time - start_time) / gv.dt)) + 1
        time_series = np.linspace(start_time, end_time, n_points)
    else:
        # 使用原始洪水过程线的时间序列
        time_series = np.array(gv.T1)
    return time_series
def reduce_time_step(current_dt):
    """减少时间步长"""
    if current_dt > 0.05:
        return current_dt * 0.5
    elif current_dt > gv.dt_min:
        return current_dt - 0.01
    else:
        return None

def get_scenario_mark(scenario_num, additional_info=""):
    """生成场景标记字符串"""
    scenario_names = {
        0: "初始时刻(即t0)",
        1: "水位小于等于汛限水位，来多少泄多少，水位、库容都不变；",
        2: "水位在防洪高水位和低水位之间",
        3:"水位与汛限水位之差很小，直接来多少泄多少，水位、库容都不变；",
    }

    mark = f"场景{scenario_num}-{scenario_names[scenario_num]}"
    if additional_info:
        mark += f"({additional_info})"

    return mark

def process_scenario0(gv, current_time):
    """场景0：初始时刻初始化"""
    # 初始水位 = 汛限水位
    Z_initial = gv.Z_L
    print(f"Z_initial={Z_initial}")

    # 初始入库流量
    Q_in_initial = gv.T_to_Q(current_time)
    # 初始下泄流量 = min(汛限水位对应泄量, 入库流量)
    Q_out_initial = min(gv.Z_to_Q(Z_initial), Q_in_initial)
    print(f"Q_out_initial={Q_out_initial}, Q_in_initial={Q_in_initial},gv.Z_toQ= {gv.Z_to_Q(Z_initial)},gv.fd_dis={gv.fd_dis}")
    # 如果初始下泄流量超过限泄值，强制限制
    if Q_out_initial >= gv.fd_dis:
        Q_out_initial = min(gv.fd_dis, Q_in_initial)
        V_calc = gv.Z_to_V(Z_initial)

        print(f"Z_initial={Z_initial}, V_calc={V_calc}, Q_out_initial={Q_out_initial}")
        scenario_mark = get_scenario_mark(0, f"Z_L={gv.Z_L}m, Q_out_initial={Q_out_initial:.3f}m³/s")
        V_change = V_calc - 0
        return FloodResult(current_time, Q_in_initial,Q_in_initial, Q_out_initial,Q_out_initial, V_calc, Z_initial,V_change, scenario_mark)

    scenario_mark = get_scenario_mark(0, f"Z_L={gv.Z_L}m")
    V_initial = gv.Z_to_V(Z_initial)
    V_change = V_initial - 0
    return FloodResult(current_time, Q_in_initial,Q_out_initial, Q_out_initial,Q_out_initial, V_initial, Z_initial,V_change, scenario_mark)

def determine_scenario(gv, curr_time, prev_result):
    """重新设计的场景判断逻辑（使用时段平均入库流量）"""
    Q_in_curr = gv.T_to_Q(curr_time)  # 当前瞬时入库

    if Q_in_curr >= gv.inflow_peak:
        gv.is_inflow_peak = True

    if prev_result.Z >= gv.Z_H:
        gv.is_overed_H = True
    # 超过了高水位，且如果用户勾选且上传新的泄量曲线，则使用新的曲线继续计算
    if gv.is_upload_new_curve and gv.use_new_curve and gv.is_overed_H:
        # 计算前保存原始的泄量曲线
        gv.original_discharge_Q = gv.discharge_Q
        gv.original_discharge_Z = gv.discharge_Z
        # 替换为新的泄量曲线，并完成后续的计算
        gv.discharge_Z = gv.temp_discharge_Z
        gv.discharge_Q = gv.temp_discharge_Q
        gv.is_used_new_curve = True
        gv.Z_to_Q = interp1d(
            gv.discharge_Z, gv.discharge_Q,
            kind='linear', bounds_error=False, fill_value="extrapolate"
        )
        print(f"at {curr_time}, use new discharge curve:{gv.use_new_curve},is_upload_new_curve:{gv.is_upload_new_curve},is_overed_H:{gv.is_overed_H},使用新的泄量曲线{gv.discharge_Q}")

    Q_out_capacity = gv.Z_to_Q(prev_result.Z)  # 当前水位对应的泄流能力
    # 打印所有条件
    print(f'在determine_scenario中 计算前打印所有条件：\n时间{curr_time}h,Q_in_curr={Q_in_curr},prev_result.Z={prev_result.Z}, Q_out_capacity={Q_out_capacity},gv.Z_rate={gv.Z_rate}, gv.is_inflow_peak={gv.is_inflow_peak},gv.is_first={gv.is_first}, is_overed_H={gv.is_overed_H}')

    if Q_in_curr <= min(gv.fd_dis,gv.Q_at_Z_L) and not gv.is_inflow_peak:
        Q_out_curr = Q_in_curr
        return Q_out_curr, 1  # 水位小于等于汛限水位，来多少泄多少，水位、库容都不变；


    elif Q_in_curr > min(gv.fd_dis,gv.Q_at_Z_L) or prev_result.Z >gv.Z_L :  # 水位在防洪高水位和低水位之间
        if gv.Z_L <= prev_result.Z <= gv.Z_H:
            Q_out_curr =min(gv.fd_dis, Q_out_capacity)
            return Q_out_curr,2
        elif prev_result.Z >= gv.Z_H:
            Q_out_curr = Q_out_capacity
            return Q_out_curr,2
    elif prev_result.Z <= gv.Z_L and gv.is_inflow_peak:  # 退水
        Q_out_curr = Q_in_curr
        return Q_out_curr, 3

def process_scenario1(gv,Q_out_curr, prev_result, curr_time, Q_in_avg):
    """处理水位等于汛限水位时的情况"""
    # print(f'at 场景1: 时间{curr_time}h,Q_in_avg={Q_in_avg},前一时刻瞬时下泄流量={prev_result.Q_out_curr} ,当前水位对应泄流能力={Q_out_curr},' f'前一时刻平均下泄流量{prev_result.Q_out_avg}, 前一时刻水位{prev_result.Z}, 前一时刻库容{prev_result.V:.3f}, ')
    Q_in_curr = gv.T_to_Q(curr_time)
    prev_Q_out = prev_result.Q_out_curr  # 前一时刻瞬时下泄流量
    Q_out_avg = (Q_out_curr + prev_Q_out) / 2  # 平均下泄流量
    V_actual = compute_storage(gv,prev_result, curr_time, Q_in_avg, Q_out_avg)
    Z_actual = gv.V_to_Z(V_actual)
    V_change = V_actual - prev_result.V
    scenario_mark = get_scenario_mark(1, f"水位{Z_actual:.3f}等于汛限水位{gv.Z_H}，平均入库={Q_in_avg:.3f},平均下泄={Q_out_avg:.3f}")
    return FloodResult(curr_time,Q_in_curr, Q_in_avg, Q_out_curr, Q_out_avg, V_actual, Z_actual, V_change, scenario_mark)

def process_scenario2(gv,Q_out_capacity, prev_result, curr_time, Q_in_avg):
    """处理水位在汛限水位以上,低于防洪高水位以下时的情况中，下泄流量不等于限泄流量的情况"""
    Q_in_curr = gv.T_to_Q(curr_time)
    print(
        f'*******************************\n at 场景21: 时间{curr_time}h,Q_in_curr = {Q_in_curr},Q_in_avg={Q_in_avg},前一时刻瞬时下泄流量={prev_result.Q_out_curr} ,当前水位对应泄流能力={Q_out_capacity},'
        f'前一时刻平均下泄流量{prev_result.Q_out_avg}, 前一时刻水位{prev_result.Z}, 前一时刻库容{prev_result.V:.3f}, ')
    prev_Q_out = prev_result.Q_out_curr  # 前一时刻瞬时下泄流量
    Q_out_guess = Q_out_capacity  # 猜测的下泄流量,就是等于Z_to_Q(prev_result.Z)
    Q_in_prev = gv.T_to_Q(prev_result.time)  # 前一时刻瞬时入库
    Q_in_avg = (Q_in_curr + Q_in_prev) / 2  # 时段平均入库
    Q_low_in = Q_in_curr  # 使得库容为正的下泄流量下限（初始为入库流量）
    converge = False
    # if gv.target_t == prev_result.time and gv.use_new_curve:
    #     gv.is_need_same_time = True
    #     curr_time = gv.target_t
    #     Q_in_curr = gv.T_to_Q(curr_time)
    #     Q_in_prev = gv.T_to_Q(prev_result.time)
    #     Q_in_avg = (Q_in_curr + Q_in_prev) / 2  # 时段平均入库
    #     Q_out_curr = Q_in_curr
    #     Q_out_avg = (Q_out_curr + prev_Q_out) / 2
    #     Z_curr = gv.Z_H
    #     Q_out_calc = gv.Z_to_Q(Z_curr)
    #     if Q_out_curr > Q_out_calc:
    #         Q_out_curr = Q_out_calc
    #     V_curr = gv.Z_to_V(Z_curr)
    #     V_change = V_curr - prev_result.V
    #     print(
    #         f'at 场景22 before iteration: 时间{curr_time}h,Q_in_curr = {Q_in_curr},Q_in_avg={Q_in_avg},前一时刻瞬时下泄流量={prev_result.Q_out_curr} ,当前水位对应泄流能力={Q_out_capacity},gv.target_t={gv.target_t},prev_result.time={prev_result.time},use_new_curve={gv.use_new_curve}')
    #     scenario_mark = get_scenario_mark(2,
    #                                       f"水位{Z_curr:.3f}等于高水位{gv.Z_H}m，为了插值按限泄值{gv.fd_dis:.3f}m³/s下泄一次")
    #     result = FloodResult(curr_time, Q_in_curr, Q_in_avg, Q_out_curr, Q_out_avg, V_curr, Z_curr, V_change,
    #                          scenario_mark)
    #     return result, curr_time
    if gv.is_inflow_peak and prev_result.Z >= gv.Z_H and gv.use_new_curve:
        if gv.is_second:
            gv.is_second = False
            Q_out_curr = gv.Z_to_Q(prev_result.Z)
            print(f'2222222222222Q_out_curr={Q_out_curr}')
            if Q_out_curr < gv.inflow_peak:
                Q_in_curr = Q_out_curr
                target_Q = Q_in_curr
                temp_delta_t = curr_time - prev_result.time
                temp_delta_Q = gv.T_to_Q(curr_time) - prev_result.Q_in_curr
                gv.second_target_t = prev_result.time + (target_Q - prev_result.Q_in_curr) * temp_delta_t / temp_delta_Q
                print(f'在{gv.second_target_t},入库流量{Q_in_curr:.3f}m³/s,出库流量{Q_out_curr:.3f}m³/s,插入一个时间段')
                Q_out_avg = (Q_out_curr + prev_Q_out) / 2
                Q_in_avg = (Q_in_curr + Q_in_prev) / 2
                V_curr = gv.Z_to_V(prev_result.Z)
                V_change = V_curr - prev_result.V
                scenario_mark = get_scenario_mark(2,
                                                  f"平均入库流量{Q_in_avg:.3f}m³/s,平均出库流量{Q_out_avg:.3f}m³/s,水位{prev_result.Z:.3f}")
                result = FloodResult(gv.second_target_t, Q_in_curr, Q_in_avg, Q_out_curr, Q_out_avg, V_curr,
                                     prev_result.Z, V_change, scenario_mark)
                return result, gv.second_target_t
    for i in range(gv.max_iterations):
        Q_out_avg = (Q_out_guess + prev_Q_out) / 2  # 时段平均下泄流量
        V_calc = compute_storage(gv, prev_result, curr_time, Q_in_avg, Q_out_avg)
        if V_calc > 0:
            Z_calc = gv.V_to_Z(V_calc)
            Q_out_calc = gv.Z_to_Q(Z_calc)
            Q_err = abs(Q_out_calc - Q_out_guess)
            print(
                f'正库容，第{i}次迭代，Q_out_guess={Q_out_guess:.3f}m³/s, Q_out_calc={Q_out_calc:.3f}m³/s, Q_err={Q_err:.3f}m³/s, V_calc={V_calc:.3f}m³, Z_calc={Z_calc:.3f}m')
            if i > 4 and Q_out_calc > gv.fd_dis and gv.is_first:
                if Z_calc < gv.Z_H:
                    print(f"水位{Z_calc:.3f}在高水位{gv.Z_H}m以下，按限泄值{gv.fd_dis:.3f}m³/s下泄")
                    Q_out_curr = gv.fd_dis
                    Q_out_avg = (Q_out_curr + prev_Q_out) / 2
                    V_calc = compute_storage(gv, prev_result, curr_time, Q_in_avg, Q_out_avg)
                    if V_calc > 0:
                        Z_calc = gv.V_to_Z(V_calc)
                        if Z_calc > gv.Z_H and gv.is_first:  # 在高水位以下和高水位以上的那一时间之间插入一个刚好等于高水位的时刻
                            print(f"水位{Z_calc:.3f}在高水位{gv.Z_H}m以上，为了插值按限泄值{gv.fd_dis:.3f}m³/s下泄一次")
                            gv.is_first = False
                            Q_out_curr = gv.fd_dis
                            Q_out_avg = (Q_out_curr + prev_Q_out) / 2
                            V_calc = compute_storage(gv, prev_result, curr_time, Q_in_avg, Q_out_avg)
                            Z_calc = gv.V_to_Z(V_calc)
                            V_change = V_calc - prev_result.V
                            scenario_mark = get_scenario_mark(2,
                                                              f"水位{Z_calc:.3f}在高水位{gv.Z_H}m以上，为了插值按限泄值{gv.fd_dis:.3f}m³/s下泄一次")
                            temp_result = FloodResult(curr_time, Q_in_curr, Q_in_avg, Q_out_curr, Q_out_avg, V_calc,
                                                      Z_calc, V_change, scenario_mark)
                            temp_delta_t = temp_result.time - prev_result.time
                            temp_delta_Z = temp_result.Z - prev_result.Z
                            target_Z = gv.Z_H
                            gv.target_t = prev_result.time + (target_Z - prev_result.Z) * temp_delta_t / temp_delta_Z
                            interp_Q_in = gv.T_to_Q(gv.target_t)
                            print(f"插值时段入库流量{interp_Q_in:.3f}m³/s,时间{gv.target_t}，水位{target_Z:.3f}")
                            Q_in_avg = (Q_in_prev + interp_Q_in) / 2
                            Z_calc = gv.Z_H
                            V_calc = gv.Z_to_V(Z_calc)
                            V_change = V_calc - prev_result.V
                            scenario_mark1 = get_scenario_mark(2,
                                                              f"水位{Z_calc:.3f}在高水位{gv.Z_H}m以上，为了插值按限泄值{gv.fd_dis:.3f}m³/s下泄一次")
                            result1 = FloodResult(gv.target_t, interp_Q_in, Q_in_avg, Q_out_curr, Q_out_avg, V_calc,
                                                 Z_calc, V_change, scenario_mark1)
                            Q_out_Z_H = gv.Z_to_Q(gv.Z_H)
                            print(f'before if Q_out_Z_H={Q_out_Z_H:.3f},Q_in_curr={Q_in_curr:.3f}')
                            if Q_out_Z_H >interp_Q_in:
                                Q_out_Z_H = interp_Q_in
                            print(f'after if Q_out_Z_H={Q_out_Z_H:.3f},Q_in_curr={Q_in_curr:.3f}')
                            scenario_mark2 = get_scenario_mark(2,
                                                              f"水位{Z_calc:.3f}在高水位{gv.Z_H}m以上，在插入点{gv.target_t},按防洪高水位的泄流能力{Q_out_Z_H:.3f}m³/s下泄一次")
                            result2 = FloodResult(gv.target_t, interp_Q_in, Q_in_avg, Q_out_Z_H, Q_out_avg, V_calc,
                                                 Z_calc, V_change, scenario_mark2)

                            return [result1,result2], gv.target_t
                        V_change = V_calc - prev_result.V
                        scenario_mark = get_scenario_mark(2,
                                                          f"水位{Z_calc:.3f}在高水位{gv.Z_H}m以下，迭代{i}次后，确定下泄流量仍大于限泄流量，按限泄值{gv.fd_dis:.3f}m³/s下泄")
                        result = FloodResult(curr_time, Q_in_curr, Q_in_avg, Q_out_curr, Q_out_avg, V_calc, Z_calc,
                                             V_change, scenario_mark)
                        return result, curr_time
                    else:
                        print(f"水位{Z_calc:.3f}在高水位{gv.Z_H}m以下，但库容为负，无法计算")
                        return notConverge(gv, prev_result, curr_time)

                elif Z_calc > gv.Z_H and gv.is_first:  # 在高水位以下和高水位以上的那一时间之间插入一个刚好等于高水位的时刻

                    print(f"水位{Z_calc:.3f}在高水位{gv.Z_H}m以上，为了插值按限泄值{gv.fd_dis:.3f}m³/s下泄一次")

                    gv.is_first = False

                    Q_out_curr = gv.fd_dis

                    Q_out_avg = (Q_out_curr + prev_Q_out) / 2

                    V_calc = compute_storage(gv, prev_result, curr_time, Q_in_avg, Q_out_avg)

                    Z_calc = gv.V_to_Z(V_calc)

                    V_change = V_calc - prev_result.V

                    scenario_mark = get_scenario_mark(2,

                                                      f"水位{Z_calc:.3f}在高水位{gv.Z_H}m以上，为了插值按限泄值{gv.fd_dis:.3f}m³/s下泄一次")

                    temp_result = FloodResult(curr_time, Q_in_curr, Q_in_avg, Q_out_curr, Q_out_avg, V_calc,

                                              Z_calc, V_change, scenario_mark)

                    temp_delta_t = temp_result.time - prev_result.time

                    temp_delta_Z = temp_result.Z - prev_result.Z

                    target_Z = gv.Z_H

                    gv.target_t = prev_result.time + (target_Z - prev_result.Z) * temp_delta_t / temp_delta_Z

                    interp_Q_in = gv.T_to_Q(gv.target_t)

                    print(f"插值时段入库流量{interp_Q_in:.3f}m³/s,时间{gv.target_t}，水位{target_Z:.3f}")

                    Q_in_avg = (Q_in_prev + interp_Q_in) / 2

                    Z_calc = gv.Z_H

                    V_calc = gv.Z_to_V(Z_calc)

                    V_change = V_calc - prev_result.V

                    scenario_mark1 = get_scenario_mark(2,f"水位{Z_calc:.3f}在高水位{gv.Z_H}m以上，为了插值按限泄值{gv.fd_dis:.3f}m³/s下泄一次")
                    result1 = FloodResult(gv.target_t, interp_Q_in, Q_in_avg, Q_out_curr, Q_out_avg, V_calc,Z_calc, V_change, scenario_mark1)
                    Q_out_Z_H = gv.Z_to_Q(gv.Z_H)
                    print(f'before if Q_out_Z_H={Q_out_Z_H:.3f},Q_in_curr={Q_in_curr:.3f}')
                    if Q_out_Z_H > interp_Q_in:
                        Q_out_Z_H = interp_Q_in
                    print(f'after if Q_out_Z_H={Q_out_Z_H:.3f},Q_in_curr={Q_in_curr:.3f}')
                    scenario_mark2 = get_scenario_mark(2,
                                                       f"水位{Z_calc:.3f}在高水位{gv.Z_H}m以上，在插入点{gv.target_t},按防洪高水位的泄流能力{Q_out_Z_H:.3f}m³/s下泄一次")
                    result2 = FloodResult(gv.target_t, interp_Q_in, Q_in_avg, Q_out_Z_H, Q_out_avg, V_calc,
                                          Z_calc, V_change, scenario_mark2)

                    return [result1, result2], gv.target_t
            elif Q_err <= gv.PR:  # 收敛，Q_err满足精度要求
                print(f'i = {i},V_calc > 0:-+-+-+-+-+-> 收敛，Q_err={Q_err}满足精度要求')
                converge = True
                if abs(Z_calc - gv.Z_L) <= gv.PR or Z_calc < gv.Z_L:
                    Z_calc = gv.Z_L
                    V_calc = gv.Z_to_V(Z_calc)
                    Q_out_calc = Q_in_curr
                    V_change = V_calc - prev_result.V
                    scenario_mark = get_scenario_mark(2,
                                                      f"at{curr_time},迭代计算水位{Z_calc:.3f}小于汛限水位{gv.Z_L}m，Q_out_calc={Q_out_calc:.3f}m³/s")
                    result = FloodResult(curr_time, Q_in_curr, Q_in_avg, Q_out_calc, Q_out_avg, V_calc, Z_calc,
                                         V_change, scenario_mark)
                    return result, curr_time
                if gv.is_inflow_peak is False and Q_out_calc > Q_in_curr:
                    Q_out_calc = Q_in_curr
                    Q_out_avg = (Q_out_calc + prev_Q_out) / 2
                    V_calc = compute_storage(gv, prev_result, curr_time, Q_in_avg, Q_out_avg)
                    Z_calc = gv.V_to_Z(V_calc)
                    V_change = V_calc - prev_result.V
                    scenario_mark = get_scenario_mark(2,
                                                      f"迭代计算{i}次，水位{Z_calc:.3f}在高水位{gv.Z_H}m以上，但还没来到洪峰,即{gv.is_inflow_peak}，所以强行出库等于入库，出库={Q_out_calc:.3f}")
                    result = FloodResult(curr_time, Q_in_curr, Q_in_avg, Q_out_calc, Q_out_avg, V_calc, Z_calc,
                                         V_change, scenario_mark)
                    return result, curr_time
                if Q_out_calc > gv.inflow_peak:
                    Q_out_calc = gv.inflow_peak
                    Q_out_avg = (Q_out_calc + prev_Q_out) / 2
                    V_calc = compute_storage(gv, prev_result, curr_time, Q_in_avg, Q_out_avg)
                    Z_calc = gv.V_to_Z(V_calc)
                    V_change = V_calc - prev_result.V
                    scenario_mark = get_scenario_mark(2,
                                                      f"迭代{i + 1}次,平均出库流量{Q_out_avg:.3f}m³/s，水位{Z_calc:.3f}")
                    result = FloodResult(curr_time, Q_in_curr, Q_in_avg, Q_out_calc, Q_out_avg, V_calc, Z_calc,
                                         V_change, scenario_mark)
                    return result, curr_time
                print(
                    f'at 收敛条件: 时间{curr_time}h,Q_in_curr = {Q_in_curr},Q_out_calc={Q_out_calc},prev result.Z = {prev_result.Z},is need same time = {gv.is_need_same_time}')
                print(f'at{curr_time}gv.is_inflow_peak = {gv.is_inflow_peak},gv.is_second = {gv.is_second}')
                if Z_calc <= gv.Z_L:
                    print(f'at{curr_time},计算水位{Z_calc:.3f}小于汛限水位{gv.Z_L}m，把水位强行拉回汛限水位')
                    Z_calc = gv.Z_L
                    V_calc = gv.Z_to_V(Z_calc)
                    Q_out_curr = Q_in_curr
                    V_change = V_calc - prev_result.V
                    scenario_mark = get_scenario_mark(2,
                                                      f"迭代{i + 1}次,平均出库流量{Q_out_avg:.3f}m³/s，水位{Z_calc:.3f}")
                    result = FloodResult(curr_time, Q_in_curr, Q_in_avg, Q_out_curr, Q_out_avg, V_calc, Z_calc,
                                         V_change, scenario_mark)
                    return result, curr_time
                if prev_result.Q_in_curr > prev_result.Q_out_curr and Q_in_curr < Q_out_calc : # 说明中间有一个入库刚好等于出库的一个点，该点水位最高
                    target_time, target_Q_in, Q_in_avg, target_Q_out, Q_out_avg, V_calc, Z_calc, V_change = find_max_H(gv,prev_result, curr_time)
                    print(f'出现最高水位，需要插值，插值时段入库流量{target_Q_in:.3f}m³/s,时间{target_time}，水位{Z_calc:.3f}')
                    scenario_mark = get_scenario_mark(2, f"迭代{i + 1}次,平均入库流量{Q_in_avg:.3f}m³/s，平均出库流量{Q_out_avg:.3f}m³/s，最高水位{Z_calc:.3f}")
                    result = FloodResult(target_time, target_Q_in, Q_in_avg, target_Q_out, Q_out_avg, V_calc, Z_calc, V_change, scenario_mark)
                    return result, target_time
                V_change = V_calc - prev_result.V
                scenario_mark = get_scenario_mark(2,
                                                  f"迭代{i + 1}次,平均出库流量{Q_out_avg:.3f}m³/s，水位{Z_calc:.3f}")
                result = FloodResult(curr_time, Q_in_curr, Q_in_avg, Q_out_calc, Q_out_avg, V_calc, Z_calc,
                                     V_change, scenario_mark)
                return result, curr_time
            else:
                # 正库容但不满足精度：进行二分搜索
                # 更新 Q_low_in 为当前使得正库容的下泄流量
                Q_low_in = Q_out_guess

                # 设置二分区间
                if Q_out_calc > Q_out_guess:
                    Q_low = Q_out_guess
                    Q_high = Q_out_calc
                else:
                    Q_low = Q_out_calc
                    Q_high = Q_out_guess

                Q_mid = (Q_low + Q_high) / 2
                print(
                    f'正库容但不满足精度: i={i}, Q_low={Q_low}, Q_high={Q_high}, Q_mid={Q_mid}')
                Q_out_guess = Q_mid
                continue
        else:
            # 负库容情况：更新 Q_high 并重新计算中点
            Q_high = Q_out_guess
            Q_mid = (Q_low_in + Q_high) / 2
            Q_out_guess = Q_mid
            print(f'负库容: i={i}, Q_low_in={Q_low_in}, Q_high={Q_high}, Q_mid={Q_mid}, Q_out_guess={Q_out_guess}')
            continue
        # 达到最大迭代次数，仍然没有收敛
    if not converge:
        print(f"!!!!!!⚠️❌ 达到最大迭代次数，仍然没有收敛，场景2在时刻{curr_time}h未完全收敛")
        # 反推算下泄流量
        V_calc = gv.Z_to_V(gv.Z_L)
        V_change = V_calc - prev_result.V
        Q_out_avg = abs(V_change / ((curr_time - prev_result.time) * 0.36) - Q_in_avg)
        Q_out_curr = Q_out_avg * 2 - prev_result.Q_out_curr
        if Q_out_curr < Q_in_curr:
            Q_out_curr = Q_in_curr

        Z_calc = gv.V_to_Z(V_calc)
        # print(f'反推算下泄流量: curr_time={curr_time}, Q_in_avg={Q_in_avg}, Q_out_avg={Q_out_avg}, V_calc={V_calc},V_change={V_change}, Z_calc={Z_calc}, Q_out_curr={Q_out_curr}')
        scenario_mark = get_scenario_mark(2, f"平均出库流量{Q_out_avg:.3f}m³/s，水位{Z_calc:.3f}")
        result = FloodResult(curr_time, Q_in_curr, Q_in_avg, Q_out_curr, Q_out_avg, V_calc, Z_calc, V_change,
                             scenario_mark)
        return result, curr_time
    # except ValueError as ve:
    # print(f'❌时间等于{curr_time}时， 计算过程插值错误：{ve}')
    # return None, curr_time

def find_max_H(gv,prev_result,curr_time):
    """
    找到最高水位，最高水位是入库等于出库的时间点
    """
    t_high = curr_time
    t_low = prev_result.time
    target_time = (t_high + t_low) / 2
    t_mid= target_time
    converge = False
    for i in range(gv.max_iterations):

        print(f'666666666target_time = {target_time}, curr_time = {curr_time}, prev_result = {prev_result}')
        target_Q_in = gv.T_to_Q(target_time)
        target_Q_out = target_Q_in
        Q_in_avg = (target_Q_in + prev_result.Q_in_curr) / 2  # 时段平均入库
        Q_out_avg = (target_Q_out + prev_result.Q_out_curr) / 2
        print(f'7777target_Q_in = {target_Q_in}, target_Q_out = {target_Q_out}')
        V_calc = compute_storage(gv,prev_result,target_time,Q_in_avg,Q_out_avg)
        V_change = V_calc - prev_result.V
        Z_calc = gv.V_to_Z(V_calc)
        target_Q_out_calc = gv.Z_to_Q(Z_calc)
        Q_err = target_Q_out_calc - target_Q_out
        print(f'99999999第{i}次计算，Q_err = {Q_err}, target_Q_in = {target_Q_in}, target_Q_out = {target_Q_out},target_Q_out_calc = {target_Q_out_calc},Z_calc = {Z_calc}')

        if abs(Q_err) < gv.PR:
            converge = True
            print(f'收敛，退出循环,{converge}')
            return target_time,target_Q_in,Q_in_avg,target_Q_out,Q_out_avg,V_calc,Z_calc,V_change
        else :

            if target_Q_out_calc > target_Q_out:
                t_high = target_time # 计算出的比假设的大，则说明时间小了，需要往大调整
                target_time = (t_high + t_low) / 2


                print(f'at if 99999999{i}次计算，Q_err = {Q_err}, t_high = {t_high}, t_low = {t_low}')
                continue
            else:

                t_low = target_time
                # t_high = t_best
                target_time = (t_high + t_low) / 2
                print(f'at else 99999999{i}次计算，Q_err = {Q_err}, t_high = {t_high}, t_low = {t_low}')
                continue
    if not converge:
        logging.warning(f"❌ 达到最大迭代次数，仍然没有收敛，无法找到最高水位对应的时间点；场景2在时刻{curr_time}h未完全收敛")



def notConverge(gv,prev_result, curr_time):


    Q_in_curr = gv.T_to_Q(curr_time)
    Q_in_prev = gv.T_to_Q(prev_result.time)      # 前一时刻瞬时入库
    Q_in_avg = (Q_in_curr + Q_in_prev) / 2  # 时段平均入库
    V_calc = gv.Z_to_V(gv.Z_L)
    V_change = V_calc - prev_result.V
    Q_out_avg = abs(V_change / ((curr_time - prev_result.time) * 0.36) - Q_in_avg)
    Q_out_curr = Q_out_avg * 2 - prev_result.Q_out_curr
    Z_calc = gv.V_to_Z(V_calc)
    print(
        f'反推算下泄流量: curr_time={curr_time}, Q_in_avg={Q_in_avg}, Q_out_avg={Q_out_avg}, V_calc={V_calc},V_change={V_change}, Z_calc={Z_calc}, Q_out_curr={Q_out_curr}')
    scenario_mark = get_scenario_mark(2, f"平均出库流量{Q_out_avg:.3f}m³/s，水位{Z_calc:.3f}")
    result = FloodResult(curr_time, Q_in_curr, Q_in_avg, Q_out_curr, Q_out_avg, V_calc, Z_calc,
                         V_change, scenario_mark)
    return result, curr_time

def process_scenario3(gv,Q_out_curr, prev_result, curr_time, Q_in_avg):
    Q_in_curr = gv.T_to_Q(curr_time)
    # print(f'at 场景3: 时间{curr_time}h,Q_in_avg={Q_in_avg},前一时刻瞬时下泄流量={prev_result.Q_out_curr} ,当前水位对应泄流能力={Q_out_curr},' f'前一时刻平均下泄流量{prev_result.Q_out_avg}, 前一时刻水位{prev_result.Z}, 前一时刻库容{prev_result.V:.3f}, ')
    Q_out_avg = Q_in_avg  # 平均下泄流量
    V_actual = compute_storage(gv,prev_result, curr_time, Q_in_avg, Q_out_avg)
    Z_actual = gv.V_to_Z(V_actual)
    V_change = V_actual - prev_result.V
    scenario_mark = get_scenario_mark(3, f"水位{Z_actual:.3f}离汛限水位只差{(Z_actual-gv.Z_L):.3f}，按限泄值{Q_out_avg:.3f}m³/s下泄")
    return FloodResult(curr_time,Q_in_curr, Q_in_avg, Q_out_curr, Q_out_avg, V_actual, Z_actual, V_change, scenario_mark)







def flood_routing(gv):
    """
    调洪计算主函数 - 确保计算持续到水位回落到汛限水位
    """

    create_interpolators(gv)
    print("✅ 插值函数创建完成")
    # 获取基础时间序列
    base_time_series = get_time_series(gv)
    time_series_list = list(base_time_series)
    print(f"✅ 基础时间序列获取完成,{time_series_list}")
    # 基础参数
    print(f'===== 开始计算，先打印参数： 汛限水位{gv.Z_L}m,防洪高水位{gv.Z_H}m,限泄流量{gv.fd_dis}m³/s =====')
    print(f'汛限水位对应的下泄流量：{gv.Z_to_Q(gv.Z_L):.3f},高水位对应的下泄流量{gv.Z_to_Q(gv.Z_H):.3f}')
    gv.output_file_name = f"调洪计算结果-{datetime.now().strftime('%m%d%H%M%S')}-{gv.fd_dis:.1f}-{gv.Z_H:.1f}"

    results = []
    gv.Z_rate = 0  # 初始水位变化率
    # 初始时刻
    initial_result = process_scenario0(gv, time_series_list[0])
    results.append(initial_result)
    gv.Q_at_Z_L = gv.Z_to_Q(gv.Z_L)
    # 主计算循环
    i = 1
    while i < len(time_series_list):
        curr_time = time_series_list[i]
        prev_result = results[-1]
        curr_dt = curr_time - prev_result.time
        Q_in_avg = (gv.T_to_Q(curr_time) + prev_result.Q_in_curr) / 2  # 时段平均入库
        current_result = None

        Q_out_guess, flag = determine_scenario(gv, curr_time, prev_result)

        if flag == 1:
            current_result = process_scenario1(gv,Q_out_curr=Q_out_guess, prev_result=prev_result, curr_time=curr_time,Q_in_avg=Q_in_avg)
            refined_time = None
        elif flag == 2:

            current_result, refined_time = process_scenario2(gv,Q_out_capacity=Q_out_guess, prev_result=prev_result,curr_time=curr_time, Q_in_avg=Q_in_avg)

            if not gv.is_used_new_curve and gv.target_t is None:
                gv.target_t = None
        elif flag == 3:
            result = process_scenario3(gv,Q_out_curr=Q_out_guess, prev_result=prev_result, curr_time=curr_time,Q_in_avg=Q_in_avg)


            if isinstance(result, tuple):
                current_result, refined_time = result
            else:
                current_result = result
                refined_time = None
        else:
            raise ValueError(f"未知场景: {flag}")

        if current_result is None:
            logging.error(f"在时刻{curr_time}h，场景{flag}处理函数返回了None")
            df, stats = create_output_dataframe(results, gv)
            output_file_path = f"../tests/output_files/未完全算完/调洪计算结果-{datetime.now().strftime('%m%d%H%M%S')}-{gv.fd_dis:.1f}-{gv.Z_H:.1f}.xlsx"
            save_results(df, stats, output_file_path)
            break
        if isinstance(current_result,FloodResult):
            results.append(current_result)
        elif isinstance(current_result, list):
            print(f'场景2返回了{len(current_result)}个结果，把它展开并加入结果列表中')
            for r in current_result:
                results.append(r)
                print(f'r in scenario2 when return more results: r={r}')
            current_result = current_result[-1]

        print(f'-------------i={i},curr_time={curr_time},flag={flag},determine 函数返回的Q_out={Q_out_guess},current_result={current_result}')
        gv.Z_rate = (current_result.Z - prev_result.Z) if current_result is not None else 0  # 大于零表示水位在上升，小于零表示水位在下降，等于零表示水位维持不变
        # 处理细化时间点
        # 定义一个精度阈值（如1e-6小时，约0.0036秒，足够满足水文计算需求）
        TIME_EPS = 1e-6



        if refined_time is not None:
            has_similar = any(abs(t - refined_time) < TIME_EPS for t in time_series_list)
            if not has_similar:
                print(f"插入细化时间点: {refined_time:.4f}h 到时间序列中")
                time_series_list.insert(i, refined_time)
            # if has_similar and gv.target_t is not None:
            #     print(f'把已经存在的target_t={gv.target_t}h插入到{time_series_list}中，仅此一次')
            #     time_series_list.insert(i, gv.target_t)
            #     gv.target_t = None


        i += 1

    # ========== 延长计算部分：直到水位回落到汛限水位附近 ==========
    print("\n=== 开始延长计算，直到水位回落到汛限水位附近 ===")
    max_extension_time = 200.0  # 最大延长计算时间，避免无限循环
    extension_step = 0.5  # 延长计算的时间步长

    last_result = results[-1]
    current_time_ext = time_series_list[-1]  # 从最后一个时间点开始

    # 检查是否需要延长计算
    if last_result.Z > gv.Z_L + gv.PR:
        print(f"洪水过程线结束时水位{last_result.Z:.3f}m仍高于汛限水位{gv.Z_L}m+精度{gv.PR}m，开始延长计算...")

        iteration_count = 0
        max_iterations = int((max_extension_time - current_time_ext) / extension_step)

        while (last_result.Z > gv.Z_L + gv.PR and
               iteration_count < max_iterations and
               current_time_ext < max_extension_time):

            iteration_count += 1
            current_time_ext += extension_step

            # 延长计算期间入库流量为0
            Q_in_curr = 0.0
            Q_in_prev = gv.T_to_Q(current_time_ext - extension_step)
            Q_in_avg = (Q_in_curr + Q_in_prev) / 2

            # 确定场景和下泄流量
            Q_out_guess, flag = determine_scenario(gv, current_time_ext, last_result)

            # 处理不同场景
            if flag == 1:
                current_result = process_scenario1(gv,Q_out_curr=Q_out_guess, prev_result=last_result,
                                                   curr_time=current_time_ext, Q_in_avg=Q_in_avg)
            elif flag == 2:
                current_result, refined_time = process_scenario2(gv,Q_out_capacity=Q_out_guess, prev_result=last_result,
                                                                  curr_time=current_time_ext, Q_in_avg=Q_in_avg)
            elif flag == 3:
                result = process_scenario3(gv,Q_out_curr=Q_out_guess, prev_result=last_result, curr_time=current_time_ext,
                                           Q_in_avg=Q_in_avg)
                if isinstance(result, tuple):
                    current_result, refined_time = result
                else:
                    current_result = result

            else:
                raise ValueError(f"未知场景: {flag}")

            if current_result is None:
                logging.error(f"在延长计算时刻{current_time_ext}h，场景{flag}处理函数返回了None")
                break

            # 更新水位变化率
            gv.Z_rate = current_result.Z - last_result.Z

            # 添加到结果列表
            results.append(current_result)
            last_result = current_result

            print(
                f"延长计算 - 时间{current_time_ext:.1f}h: 水位{current_result.Z:.3f}m, 下泄{current_result.Q_out_curr:.3f}m³/s, 场景{flag}")

            # 如果水位已经回落到目标范围，提前结束
            if current_result.Z <= gv.Z_L + gv.PR:
                print(f"✅ 水位已回落到汛限水位附近({current_result.Z:.3f}m)，延长计算结束")
                break

        if iteration_count >= max_iterations:
            print(f"⚠️ 达到最大延长计算次数，水位{last_result.Z:.3f}m仍高于目标值")
        elif current_time_ext >= max_extension_time:
            print(f"⚠️ 达到最大延长计算时间，水位{last_result.Z:.3f}m仍高于目标值")
    else:
        print(f"✅ 洪水过程线结束时水位{last_result.Z:.3f}m已在汛限水位附近，无需延长计算")




    # 把原始泄量数据恢复
    if gv.is_used_new_curve:
        gv.discharge_Z = gv.original_discharge_Z
        gv.discharge_Q = gv.original_discharge_Q
        gv.Z_to_Q = interp1d(
            gv.discharge_Z, gv.discharge_Q,
            kind='linear', bounds_error=False, fill_value="extrapolate"
        )
    # 重置
    gv.is_inflow_peak = False
    gv.is_first = True
    gv.is_overed_H = False
    gv.is_used_new_curve = False
    # 输出结果
    df, stats =create_output_dataframe(results, gv)
    output_file_path = f"../tests/output_files/调洪计算结果-{datetime.now().strftime('%m%d%H%M%S')}-{gv.fd_dis:.1f}-{gv.Z_H:.1f}.xlsx"
    save_results(df, stats, output_file_path)
    return results
def create_output_dataframe(results, gv):
    """将调洪计算结果转换为DataFrame并计算关键统计值"""
    # 创建DataFrame

    data = {
        '时间(h)': [float(r.time) for r in results],
        '入库流量(m³/s)': [round(float(r.Q_in_curr),4) for r in results],
        '平均入库流量(m³/s)': [round(float(r.Q_in_avg),4) for r in results],
        '下泄流量(m³/s)': [round(float(r.Q_out_curr),4) for r in results],
        '平均下泄流量(m³/s)': [round(float(r.Q_out_avg),4) for r in results],
        # '水位->下泄流量': [round(float(Q_to_water_list[i]), 4) for i in range(len(Q_to_water_list))],# 由水位插值下泄流量,为了测试
        '水位(m)': [round(float(r.Z), 4) for r in results],
        '库容(万m³)': [round(float(r.V), 4) for r in results],
        '库容变化量(万m³)': [round(float(r.V_change), 4) for r in results],
        '场景标记': [r.scenario for r in results]

    }

    df = pd.DataFrame(data)
    pd.set_option('display.max_columns', None)
    print(f'✅ DataFrame创建完成\n{df}')


    # 计算关键统计值
    max_Z_index = df['水位(m)'].idxmax()
    max_Q_out_index = df['下泄流量(m³/s)'].idxmax()
    # 计算总入库流量和总下泄流量
    total_inflow = 0
    total_outflow = 0
    for i in range(1, len(results)):
        dt_h = results[i].time - results[i - 1].time
        total_inflow += (results[i].Q_in_curr + results[i - 1].Q_in_curr) * 0.5 * dt_h * 3600
        total_outflow += (results[i].Q_out_curr + results[i - 1].Q_out_curr) * 0.5 * dt_h * 3600

    # 计算库容变化
    initial_V = results[0].V
    final_V = results[-1].V
    storage_change = final_V - initial_V

    # 水量平衡检查
    water_balance_error = total_inflow - total_outflow - storage_change
    water_balance_relative_error = abs(water_balance_error) / total_inflow if total_inflow > 0 else 0
    print(f'init_V = {initial_V:.2f}, final_V = {final_V:.2f}, storage_change = {storage_change:.2f}')
    print(f'inflow = {total_inflow:.2f}, outflow = {total_outflow:.2f}, 绝对误差 = {water_balance_error:.2f}, 相对误差 = {(water_balance_relative_error)*100:.2f}%')

    if water_balance_relative_error > 0.01:  # 1%误差
        logging.warning(f"水量平衡误差较大: {water_balance_error:.1f}m³, 相对误差 {water_balance_relative_error:.4%}")

    # 超防洪高水位时长
    exceed_Z_H_duration = len(df[df['水位(m)'] >= gv.Z_H]) * (df['时间(h)'].iloc[1] - df['时间(h)'].iloc[0])

    stats = {
        '最高水位(m)': df.loc[max_Z_index, '水位(m)'],
        '最高水位时刻(h)': df.loc[max_Z_index, '时间(h)'],
        '最大下泄流量(m³/s)': df.loc[max_Q_out_index, '下泄流量(m³/s)'],
        '最大下泄时刻(h)': df.loc[max_Q_out_index, '时间(h)'],
        '总来水总量(万m³)': total_inflow / 10000,
        '总下泄总量(万m³)': total_outflow / 10000,
        '库容变化量(万m³)': storage_change / 10000,
        '水量平衡误差(万m³)': water_balance_error / 10000,
        '超防洪高水位时长(h)': exceed_Z_H_duration,
        '最大库容(万m³)':df['库容(万m³)'].max(),
    }

    return df, stats


def save_results(df, stats, output_path):
    import os

    from openpyxl.styles import Alignment

    # 创建结果目录
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    # 使用 ExcelWriter 写入多个 sheet
    with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
        # 写入调洪过程
        df.to_excel(writer, sheet_name='调洪过程', index=False)
        # 写入关键统计值
        stats_df = pd.DataFrame(list(stats.items()), columns=['统计项', '值'])
        stats_df.to_excel(writer, sheet_name='关键统计值', index=False)

        # 获取 workbook 对象
        workbook = writer.book

        for sheet_name in ['调洪过程', '关键统计值']:
            worksheet = workbook[sheet_name]

            # === 冻结第一行 ===
            worksheet.freeze_panes = 'A2'

            # === 设置所有单元格居中对齐 ===
            # 遍历所有行和列
            for row in worksheet.iter_rows(min_row=1, max_row=worksheet.max_row, max_col=worksheet.max_column):
                for cell in row:
                    cell.alignment = Alignment(horizontal='center', vertical='center')

            # === 自动调整列宽（在设置完内容后再调整）===
            for column in worksheet.columns:
                max_length = 0
                col_letter = column[0].column_letter
                for cell in column:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(str(cell.value))
                    except:
                        pass
                adjusted_width = min(max_length + 2, 20)  # 加上边距，限制最大宽度
                worksheet.column_dimensions[col_letter].width = adjusted_width

    # 打印统计值
    print("\n=== 调洪计算关键统计值 ===")
    for key, value in stats.items():
        print(f"{key}: {value}")

    print(f"\n结果已保存至: {output_path}")


if __name__ == "__main__":
    gv = GlobalVar()
    gv.input_files_paths = ["../../Files/input_files/水位库容.xlsx", "../../Files/input_files/下泄相关数据.xlsx",
                        "../../Files/input_files/洪水过程线.xlsx"]

    # 输入参数
    fd_dis_input = input(f"当前限泄值是{gv.fd_dis}m³/s，输入数字更新限泄值，按回车键使用默认值：")
    if fd_dis_input:
        gv.fd_dis = float(fd_dis_input)
    Z_H_input = input(f"当前防洪高水位是{gv.Z_H}m，输入数字更新防洪高水位，按回车键使用默认值：")
    if Z_H_input:
        gv.Z_H = float(Z_H_input)
    # 时间序列选择

    use_equal_input = input(
        f"当前使用{'等间隔' if gv.use_equal_time_series else '原始'}时间序列，输入1使用等间隔，输入0使用原始序列，按回车键使用默认值：")
    if use_equal_input.strip():
        gv.use_equal_time_series = (use_equal_input == "1")
    print(f"当前参数：限泄值{gv.fd_dis}m³/s，防洪高水位{gv.Z_H}m,时间序列{'等间隔' if gv.use_equal_time_series else '原始'}")

    # 1. 读取数据
    read_data(gv)  # 1. 读取数据
    print("✅ 数据读取完成")

    print("开始调洪计算...")
    flood_routed_results = flood_routing(gv)
    print("✅ 调洪计算完成")

    df, stats = create_output_dataframe(flood_routed_results, gv)

    # 6. 保存结果
    output_file_path = f"../tests/output_files/调洪计算结果-{datetime.now().strftime('%m%d%H%M%S')}-{gv.fd_dis:.1f}-{gv.Z_H:.1f}.xlsx"
    save_results(df, stats, output_file_path)
    # # 画图
    # from ploting import plot_func
    # plot_func(df['时间(h)'],df['入库流量(m³/s)'],df['下泄流量(m³/s)'],df['水位(m)'])
