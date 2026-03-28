/// Token 记录模型
class TokenRecord {
  final int id;
  final int amount;
  final int balanceAfter;
  final String transactionType;
  final String? description;
  final DateTime createdAt;
  
  TokenRecord({
    required this.id,
    required this.amount,
    required this.balanceAfter,
    required this.transactionType,
    this.description,
    required this.createdAt,
  });
  
  factory TokenRecord.fromJson(Map<String, dynamic> json) {
    return TokenRecord(
      id: json['id'],
      amount: json['amount'],
      balanceAfter: json['balance_after'],
      transactionType: json['transaction_type'],
      description: json['description'],
      createdAt: DateTime.parse(json['created_at']),
    );
  }
  
  static const _typeLabels = {
    'signin': {'zh': '每日签到', 'en': 'Daily Sign-in'},
    'menu_recognition': {'zh': '菜单识别', 'en': 'Menu Recognition'},
    'travel_planning': {'zh': '旅游规划', 'en': 'Travel Planning'},
    'gift': {'zh': '系统赠送', 'en': 'System Gift'},
  };

  String typeDisplay([String lang = 'en']) =>
      _typeLabels[transactionType]?[lang] ??
      (lang == 'zh' ? '其他' : 'Other');
  
  bool get isIncome => amount > 0;
}

