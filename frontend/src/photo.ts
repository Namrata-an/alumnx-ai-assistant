/** Reads the text in a photo. This happens in the browser: the photo is never uploaded. */
export async function readPhoto(photo: File) {
  const { createWorker } = await import("tesseract.js"); // loaded only when someone picks a photo
  const worker = await createWorker("eng");
  try {
    return (await worker.recognize(photo)).data.text;
  } finally {
    await worker.terminate();
  }
}
