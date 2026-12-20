import '../entities/trip_entity.dart';
import '../repositories/trip_repository.dart';

class CreateTripUseCase {
  final TripRepository repository;

  CreateTripUseCase(this.repository);

  Future<TripEntity> call({
    required String name,
    String? origin,
    String? destination,
    DateTime? tripStartDate,
    DateTime? tripEndDate,
    String? coverImageUrl,
  }) {
    return repository.createTrip(
      name: name,
      origin: origin,
      destination: destination,
      tripStartDate: tripStartDate,
      tripEndDate: tripEndDate,
      coverImageUrl: coverImageUrl,
    );
  }
}
