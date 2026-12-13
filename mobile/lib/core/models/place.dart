class Place {
  const Place({
    required this.id,
    required this.name,
    required this.description,
    required this.latitude,
    required this.longitude,
    required this.isActive,
  });

  final int id;
  final String name;
  final String description;
  final double latitude;
  final double longitude;
  final bool isActive;

  factory Place.fromJson(Map<String, dynamic> json) {
    return Place(
      id: json['id'] as int,
      name: json['name'] as String,
      description: (json['description'] as String?) ?? '',
      latitude: double.parse(json['latitude'].toString()),
      longitude: double.parse(json['longitude'].toString()),
      isActive: json['is_active'] as bool? ?? true,
    );
  }
}
