class Place {
  const Place({
    required this.id,
    required this.name,
    required this.description,
    required this.latitude,
    required this.longitude,
    required this.city,
    required this.district,
    required this.averageRating,
    required this.reviewCount,
  });

  final String id;
  final String name;
  final String description;
  final double latitude;
  final double longitude;
  final String city;
  final String district;
  final double? averageRating;
  final int reviewCount;

  factory Place.fromJson(Map<String, dynamic> json) {
    return Place(
      id: json['id'] as String,
      name: json['name'] as String,
      description: (json['description'] as String?) ?? '',
      latitude: double.parse(json['latitude'].toString()),
      longitude: double.parse(json['longitude'].toString()),
      city: (json['city'] as String?) ?? '',
      district: (json['district'] as String?) ?? '',
      averageRating: (json['average_rating'] as num?)?.toDouble(),
      reviewCount: (json['review_count'] as int?) ?? 0,
    );
  }
}
