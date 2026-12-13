abstract class BaseRepository<T> {
  Future<List<T>> getAll();
  Future<T?> getById(String id);
}
