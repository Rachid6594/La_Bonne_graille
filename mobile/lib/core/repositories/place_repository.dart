import 'dart:convert';

import 'package:http/http.dart' as http;

import '../models/place.dart';
import 'base_repository.dart';

class PlaceRepository implements BaseRepository<Place> {
  PlaceRepository({
    this.baseUrl = 'http://10.0.2.2:8000',
    http.Client? client,
  }) : _client = client ?? http.Client();

  final String baseUrl;
  final http.Client _client;

  @override
  Future<List<Place>> getAll() async {
    final response = await _client.get(Uri.parse('$baseUrl/api/places/'));
    if (response.statusCode != 200) {
      throw Exception('Failed to load places (${response.statusCode})');
    }
    final List<dynamic> data = jsonDecode(response.body) as List<dynamic>;
    return data
        .map((json) => Place.fromJson(json as Map<String, dynamic>))
        .toList();
  }

  @override
  Future<Place?> getById(String id) async {
    final response = await _client.get(Uri.parse('$baseUrl/api/places/$id/'));
    if (response.statusCode == 404) return null;
    if (response.statusCode != 200) {
      throw Exception('Failed to load place (${response.statusCode})');
    }
    return Place.fromJson(jsonDecode(response.body) as Map<String, dynamic>);
  }
}
