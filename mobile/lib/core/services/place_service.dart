import '../models/place.dart';
import '../repositories/place_repository.dart';

class PlaceService {
  PlaceService({PlaceRepository? repository})
      : _repository = repository ?? PlaceRepository();

  final PlaceRepository _repository;

  Future<List<Place>> listPlaces() => _repository.getAll();

  Future<Place?> getPlace(String id) => _repository.getById(id);
}
