#!/bin/bash
# -*- coding: utf-8 -*-
# 长期持有买入池系统自动化部署脚本

set -e  # 遇到错误时退出

# 颜色输出
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# 配置
PROJECT_DIR="/Users/jiangby/Dev/stock"
VENV_DIR=".venv"
PYTHON_CMD=".venv/bin/python"
PIP_CMD=".venv/bin/pip"
LOG_DIR="./logs"
DB_PATH="positions.db"

# 函数：打印带颜色的消息
print_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

print_step() {
    echo ""
    echo -e "${GREEN}===> $1${NC}"
}

# 检查命令是否存在
check_command() {
    if ! command -v $1 &> /dev/null
    then
        print_error "$1 未安装，请先安装"
        exit 1
    fi
}

# 检查 Python 版本
check_python() {
    print_step "检查 Python 版本..."

    if command -v python3 &> /dev/null; then
        PYTHON_CMD="python3"
    else
        PYTHON_CMD="python"
    fi

    PY_VERSION=$($PYTHON_CMD --version 2>&1 | awk '{print $2}')
    MAJOR_VERSION=$(echo $PY_VERSION | cut -d. -f1)

    if [ "$MAJOR_VERSION" -lt 3 ]; then
        print_error "需要 Python 3.9 或更高版本"
        exit 1
    fi

    print_info "Python 版本: $PY_VERSION (符合要求)"
}

# 创建虚拟环境
setup_venv() {
    print_step "创建/激活虚拟环境..."

    if [ -d "$VENV_DIR" ]; then
        print_info "虚拟环境已存在，跳过创建"
    else
        print_info "创建虚拟环境..."
        python3 -m venv "$VENV_DIR"
        print_info "虚拟环境创建完成"
    fi

    # 激活虚拟环境
    source "$VENV_DIR/bin/activate"
    PYTHON_CMD="$VENV_DIR/bin/python"
    PIP_CMD="$VENV_DIR/bin/pip"

    print_info "虚拟环境已激活: $VENV_DIR"
}

# 安装依赖
install_dependencies() {
    print_step "安装 Python 依赖..."

    if [ ! -f "requirements.txt" ]; then
        print_error "requirements.txt 文件不存在"
        exit 1
    fi

    $PIP_CMD install -r requirements.txt

    print_info "依赖安装完成"
}

# 配置系统
setup_config() {
    print_step "配置系统..."

    # 创建必要的目录
    mkdir -p "$LOG_DIR"
    mkdir -p "reports"
    mkdir -p "reports/long_term"
    mkdir -p "cache"
    mkdir -p "backups"
    mkdir -p "tests"
    mkdir -p "positions"

    print_info "目录结构创建完成"
}

# 初始化数据库
init_database() {
    print_step "初始化数据库..."

    $PYTHON_CMD db_init.py --init

    print_info "数据库初始化完成"
}

# 验证安装
verify_installation() {
    print_step "验证安装..."

    # 检查核心模块是否可以导入
    echo "测试核心模块导入..."
    $PYTHON_CMD -c "
import sys
sys.path.insert(0, '.')
try:
    import config
    import data_fetcher
    import long_term_filter
    import long_term_analyzer
    import ranking_engine
    import position_tracker
    print('所有核心模块导入成功')
except ImportError as e:
    print(f'模块导入失败: {e}')
    sys.exit(1)
"

    print_info "系统验证通过"
}

# 运行测试
run_tests() {
    print_step "运行测试..."

    cd "$PROJECT_DIR/tests"

    # 运行集成测试
    if [ -f "test_integration.py" ]; then
        $PYTHON_CMD test_integration.py -v
    else
        print_warning "未找到测试文件，跳过测试"
    fi

    cd "$PROJECT_DIR"
}

# 配置定时任务（可选）
setup_crontab() {
    print_step "配置定时任务（需要 sudo 权限）..."

    echo ""
    echo "添加以下定时任务到 crontab："
    echo "# 长期买入池每日任务"
    echo "0 17 * * * cd $PROJECT_DIR && $PYTHON_CMD long_term_pool.py >> logs/cron.log 2>&1"
    echo ""
    echo "添加方法："
    echo "1. 运行: crontab -e"
    echo "2. 添加上述内容"
    echo "3. 保存并退出"

    read -p "是否现在配置 crontab? (y/n): " -n 1 -r
    if [ "$REPLY" = "y" ]; then
        crontab -e
        print_info "Crontab 配置完成"
    fi
}

# 创建启动脚本
create_startup_script() {
    print_step "创建启动脚本..."

    cat > start.sh << 'EOF'
#!/bin/bash
# 长期持有买入池系统启动脚本

cd "$(cd "$(dirname "$0")" && pwd)"

# 激活虚拟环境
if [ -d ".venv" ]; then
    source .venv/bin/activate
fi

# 检查数据库
if [ ! -f "positions.db" ]; then
    echo "初始化数据库..."
    python db_init.py --init
fi

# 生成今日买入池
echo "生成长期买入池..."
python long_term_pool.py --email

echo "启动完成！"
EOF

    chmod +x start.sh
    print_info "启动脚本已创建: start.sh"
}

# 主安装流程
install() {
    echo ""
    echo -e "${GREEN}========================================${NC}"
    echo -e "${GREEN}  长期持有买入池系统安装向导${NC}"
    echo -e "${GREEN}========================================${NC}"
    echo ""

    check_command python3
    check_python
    setup_venv
    install_dependencies
    setup_config
    init_database
    verify_installation
    create_startup_script

    echo ""
    echo -e "${GREEN}========================================${NC}"
    echo -e "${GREEN}           安装完成！${NC}"
    echo -e "${GREEN}========================================${NC}"
    echo ""
    echo "后续步骤："
    echo "1. 配置 Tushare Token: 编辑 config.py 或 config_extended.py"
    echo "2. 运行系统: bash start.sh 或 python long_term_pool.py"
    echo "3. 启动看板: streamlit run dashboard/app.py"
    echo ""
    echo "详细文档："
    echo "  - 使用说明: README.md"
    echo "  - 部署文档: DEPLOYMENT.md"
    echo "  - 故障排查: TROUBLESHOOTING.md"
    echo ""
}

# 更新代码
update() {
    print_step "更新代码..."

    if [ -d ".git" ]; then
        print_info "从 Git 拉取最新代码..."
        git pull
        print_info "代码更新完成"
    else
        print_warning "项目不是 Git 仓库，跳过更新"
    fi
}

# 卸载
uninstall() {
    print_warning "这将删除虚拟环境，是否继续？(y/n): "
    read -p "" -n 1 -r
    if [ "$REPLY" != "y" ]; then
        echo "取消卸载"
        exit 0
    fi

    print_step "卸载系统..."

    # 停止可能运行的看板
    pkill -f streamlit || true

    # 删除虚拟环境
    if [ -d "$VENV_DIR" ]; then
        rm -rf "$VENV_DIR"
        print_info "虚拟环境已删除"
    fi

    print_info "卸载完成"
}

# 主菜单
show_menu() {
    echo ""
    echo -e "${GREEN}长期持有买入池系统管理工具${NC}"
    echo ""
    echo "请选择操作："
    echo "  1) 安装系统"
    echo "  2) 更新代码"
    echo "  3) 运行买入池"
    echo "  4) 启动看板"
    echo "  5) 运行测试"
    echo "  6) 配置定时任务"
    echo "  7) 卸载系统"
    echo "  8) 退出"
    echo ""
}

# 主函数
main() {
    cd "$PROJECT_DIR"

    if [ "$1" == "install" ]; then
        install
    elif [ "$1" == "update" ]; then
        update
    elif [ "$1" == "pool" ]; then
        $PYTHON_CMD long_term_pool.py
    elif [ "$1" == "dashboard" ]; then
        streamlit run dashboard/app.py
    elif [ "$1" == "test" ]; then
        run_tests
    elif [ "$1" == "crontab" ]; then
        setup_crontab
    elif [ "$1" == "uninstall" ]; then
        uninstall
    else
        show_menu

        read -p "请选择 (1-8): " choice
        case $choice in
            1)
                install
                ;;
            2)
                update
                ;;
            3)
                $PYTHON_CMD long_term_pool.py
                ;;
            4)
                streamlit run dashboard/app.py
                ;;
            5)
                run_tests
                ;;
            6)
                setup_crontab
                ;;
            7)
                uninstall
                ;;
            8)
                echo "退出"
                ;;
            *)
                print_error "无效选择"
                ;;
        esac
    fi
}

# 执行主函数
main "$@"
