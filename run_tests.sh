#!/bin/bash

# 后端API测试自动化脚本
# 用法: ./run_tests.sh [quick|full]

set -e  # 遇到错误立即退出

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# 打印函数
print_header() {
    echo -e "${GREEN}========================================${NC}"
    echo -e "${GREEN}  $1${NC}"
    echo -e "${GREEN}========================================${NC}"
}

print_info() {
    echo -e "${YELLOW}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# 检查Python环境
check_python() {
    print_info "检查Python环境..."
    if ! command -v python &> /dev/null; then
        print_error "Python未安装"
        exit 1
    fi
    print_success "Python已安装: $(python --version)"
}

# 检查依赖
check_dependencies() {
    print_info "检查依赖库..."
    if ! python -c "import requests" 2>/dev/null; then
        print_info "安装requests库..."
        pip install requests
    fi
    print_success "依赖库已就绪"
}

# 检查后端服务
check_backend() {
    print_info "检查后端服务..."
    if curl -s http://localhost:8000/health > /dev/null 2>&1; then
        print_success "后端服务正在运行"
        return 0
    else
        print_error "后端服务未运行"
        print_info "请先启动后端服务:"
        echo "  cd backend"
        echo "  uvicorn app.main:app --reload"
        return 1
    fi
}

# 快速健康检查
run_quick_check() {
    print_header "快速健康检查"
    if python quick_health_check.py; then
        print_success "快速检查通过"
        return 0
    else
        print_error "快速检查失败"
        return 1
    fi
}

# 完整测试
run_full_test() {
    print_header "运行完整API测试"
    
    # 创建测试结果目录
    mkdir -p test_results
    
    # 生成时间戳
    TIMESTAMP=$(date +%Y%m%d_%H%M%S)
    LOG_FILE="test_results/test_${TIMESTAMP}.log"
    
    print_info "测试结果将保存到: $LOG_FILE"
    
    # 运行测试并保存输出
    if python test_backend_api.py 2>&1 | tee "$LOG_FILE"; then
        print_success "完整测试完成"
        print_info "测试日志: $LOG_FILE"
        return 0
    else
        print_error "测试过程中出现错误"
        print_info "查看详细日志: $LOG_FILE"
        return 1
    fi
}

# 主函数
main() {
    print_header "后端API测试自动化"
    
    # 检查环境
    check_python
    check_dependencies
    
    # 检查后端服务
    if ! check_backend; then
        exit 1
    fi
    
    # 根据参数选择测试类型
    case "${1:-full}" in
        quick)
            run_quick_check
            ;;
        full)
            run_quick_check
            echo ""
            run_full_test
            ;;
        *)
            print_error "未知参数: $1"
            echo "用法: $0 [quick|full]"
            echo "  quick - 快速健康检查"
            echo "  full  - 完整测试（默认）"
            exit 1
            ;;
    esac
    
    # 测试完成
    echo ""
    print_header "测试完成"
    print_info "查看API文档: http://localhost:8000/docs"
}

# 执行主函数
main "$@"
