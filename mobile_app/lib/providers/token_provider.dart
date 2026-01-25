import 'package:flutter/foundation.dart';

import '../services/api_service.dart';
import '../models/token_record.dart';

/// Token 状态管理
class TokenProvider extends ChangeNotifier {
  int _balance = 0;
  List<TokenRecord> _records = [];
  bool _isLoading = false;
  
  int get balance => _balance;
  List<TokenRecord> get records => _records;
  bool get isLoading => _isLoading;
  
  final ApiService _apiService = ApiService();
  
  /// 加载 Token 余额
  Future<void> loadBalance() async {
    try {
      final data = await _apiService.getTokenBalance();
      if (data != null) {
        _balance = data['balance'] ?? 0;
        notifyListeners();
      }
    } catch (e) {
      debugPrint('加载 Token 余额失败: $e');
    }
  }
  
  /// 加载 Token 记录
  Future<void> loadRecords({int limit = 20}) async {
    _isLoading = true;
    notifyListeners();
    
    try {
      final data = await _apiService.getTokenRecords(limit: limit);
      if (data != null) {
        final recordList = data as List;
        _records = recordList.map((item) => TokenRecord.fromJson(item)).toList();
      }
    } catch (e) {
      debugPrint('加载 Token 记录失败: $e');
    } finally {
      _isLoading = false;
      notifyListeners();
    }
  }
  
  /// 扣除 Token
  void deductTokens(int amount) {
    _balance -= amount;
    notifyListeners();
  }
  
  /// 增加 Token
  void addTokens(int amount) {
    _balance += amount;
    notifyListeners();
  }
}

