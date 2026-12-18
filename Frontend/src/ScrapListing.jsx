
import { useState } from 'react'
import './ScrapListing.css'

function ScrapListing({ onCancel, onSubmit }) {
  const [material, setMaterial] = useState('Metal')
  const [weight, setWeight] = useState('')
  const [location, setLocation] = useState('')
  const [photos, setPhotos] = useState([])

  const handlePhotos = (e) => {
    const selected = Array.from(e.target.files)

    if (selected.length < 1 || selected.length > 3) {
      alert('Please select between 1 and 3 photos.')
      e.target.value = ''
      return
    }

    const invalidFile = selected.find(
      (file) => !file.type.startsWith('image/')
    )

    if (invalidFile) {
      alert('Only image files are allowed.')
      e.target.value = ''
      return
    }

    setPhotos(selected)
  }

  const removePhoto = (index) => {
    setPhotos((previous) =>
      previous.filter((_, i) => i !== index)
    )
  }

  const handleSubmit = (e) => {
    e.preventDefault()

    const estimatedWeight = Number(weight)

    if (!estimatedWeight || estimatedWeight <= 0 || estimatedWeight > 1000) {
      alert('Enter a weight between 0.1 kg and 1000 kg.')
      return
    }

    if (!location.trim()) {
      alert('Please enter your pickup location.')
      return
    }

    if (photos.length < 1 || photos.length > 3) {
      alert('Please upload 1 to 3 scrap photos.')
      return
    }

    onSubmit({
      material,
      weight: estimatedWeight,
      location: location.trim(),
      photos
    })
  }

  return (
    <div className="listing-form-container">
      <div className="listing-form-header">
        <div>
          <span>SELLER SECTION</span>
          <h2>Create Scrap Listing</h2>
          <p>
            Share your scrap details and connect with suitable recycling dealers.
          </p>
        </div>

        <button type="button" onClick={onCancel}>
          ← Back
        </button>
      </div>

      <form className="listing-form" onSubmit={handleSubmit}>
        <label htmlFor="material">Scrap Material</label>

        <select
          id="material"
          value={material}
          onChange={(e) => setMaterial(e.target.value)}
          required
        >
          <option value="Metal">Metal</option>
          <option value="Wood">Wood</option>
          <option value="E-Waste">E-Waste</option>
          <option value="Glass">Glass</option>
          <option value="Plastic">Plastic</option>
        </select>

        <label htmlFor="weight">Estimated Weight (in kg)</label>

        <input
          id="weight"
          type="number"
          min="0.1"
          max="1000"
          step="0.1"
          placeholder="Example: 10"
          value={weight}
          onChange={(e) => setWeight(e.target.value)}
          required
        />

        <label htmlFor="location">Pickup Location</label>

        <input
          id="location"
          type="text"
          placeholder="Enter your pickup area or address"
          value={location}
          onChange={(e) => setLocation(e.target.value)}
          required
        />

        <label htmlFor="photos">
          Upload Scrap Photos (1–3 images)
        </label>

        <input
          id="photos"
          type="file"
          accept="image/*"
          multiple
          onChange={handlePhotos}
          required
        />

        <p className="photo-help">
          Upload clear photos of your scrap material. Maximum 3 images.
        </p>

        {photos.length > 0 && (
          <div className="selected-photos">
            <h4>Selected Photos ({photos.length}/3)</h4>

            {photos.map((photo, index) => (
              <div
                className="selected-photo-item"
                key={`${photo.name}-${index}`}
              >
                <span>📷 {photo.name}</span>

                <button
                  type="button"
                  onClick={() => removePhoto(index)}
                  aria-label={`Remove ${photo.name}`}
                >
                  Remove
                </button>
              </div>
            ))}
          </div>
        )}

        <button className="listing-submit" type="submit">
          Submit Scrap Listing →
        </button>
      </form>
    </div>
  )
}

export default ScrapListing
