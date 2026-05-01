import { useCallback } from "react";
import { useDropzone } from "react-dropzone";
import { Upload, FileText } from "lucide-react";

export default function FileUpload({ onUpload, isLoading }) {
  const onDrop = useCallback(
    (accepted) => {
      if (accepted.length > 0) onUpload(accepted[0]);
    },
    [onUpload]
  );

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: { "text/plain": [".txt"] },
    multiple: false,
    disabled: isLoading,
  });

  return (
    <div
      {...getRootProps()}
      className="rounded-2xl border-2 border-dashed p-12 text-center cursor-pointer transition-all duration-300"
      style={{
        borderColor: isDragActive ? "var(--color-accent)" : "var(--color-border)",
        backgroundColor: isDragActive ? "rgba(6, 182, 212, 0.05)" : "var(--color-bg-card)",
      }}
    >
      <input {...getInputProps()} />
      <div className="flex flex-col items-center gap-4">
        {isLoading ? (
          <>
            <div className="w-12 h-12 rounded-full border-4 border-t-transparent animate-spin"
              style={{ borderColor: "var(--color-border)", borderTopColor: "transparent",
                borderRightColor: "var(--color-accent)" }} />
            <p className="text-sm" style={{ color: "var(--color-text-secondary)" }}>
              Parsing chat...
            </p>
          </>
        ) : (
          <>
            <div className="w-16 h-16 rounded-2xl flex items-center justify-center"
              style={{ backgroundColor: "var(--color-bg-hover)" }}>
              {isDragActive ? <FileText size={28} style={{ color: "var(--color-accent)" }} /> : <Upload size={28} style={{ color: "var(--color-text-muted)" }} />}
            </div>
            <div>
              <p className="text-base font-medium" style={{ color: "var(--color-text-primary)" }}>
                {isDragActive ? "Drop your chat export here" : "Upload WhatsApp Chat Export"}
              </p>
              <p className="text-sm mt-1" style={{ color: "var(--color-text-muted)" }}>
                Drag & drop a .txt file or click to browse
              </p>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
