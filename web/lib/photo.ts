/** Big enough to read handwriting, and small enough to send from a phone. */
const LONGEST_SIDE = 1600;
// What the backend takes is a bit more than this.
const MAX_BYTES = 1_400_000;

/**
 * Makes a photo smaller and turns it into a JPEG, whatever the phone made. This also drops what the
 * phone saved with it, like the place where it was taken.
 */
export async function shrink(photo: Blob): Promise<Blob> {
  const url = URL.createObjectURL(photo);
  try {
    const image = new Image();
    image.src = url;
    await image.decode();
    const scale = Math.min(1, LONGEST_SIDE / Math.max(image.naturalWidth, image.naturalHeight));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(image.naturalWidth * scale);
    canvas.height = Math.round(image.naturalHeight * scale);
    const paper = canvas.getContext("2d")!;
    // A JPEG can't be see-through, and black would hide the writing.
    paper.fillStyle = "#ffffff";
    paper.fillRect(0, 0, canvas.width, canvas.height);
    paper.drawImage(image, 0, 0, canvas.width, canvas.height);
    for (const quality of [0.85, 0.6, 0.35]) {
      const small = await new Promise<Blob | null>((done) =>
        canvas.toBlob(done, "image/jpeg", quality),
      );
      if (small && small.size <= MAX_BYTES) return small;
    }
  } catch {
    // Not a picture, or a kind this browser can't show.
  } finally {
    URL.revokeObjectURL(url);
  }
  throw new Error("I can't open that photo. Please try another one, or type your list.");
}
