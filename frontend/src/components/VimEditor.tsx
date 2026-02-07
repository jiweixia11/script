import React, { useEffect, useState } from 'react';
import CodeMirror from '@uiw/react-codemirror';
import { vim } from '@replit/codemirror-vim';
import { markdown } from '@codemirror/lang-markdown';
import { EditorView } from '@codemirror/view';

interface VimEditorProps {
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
  className?: string;
  autoFocus?: boolean;
}

export default function VimEditor({ 
  value, 
  onChange, 
  placeholder,
  className,
  autoFocus 
}: VimEditorProps) {
  // Custom theme to match the app's dark mode
  const customTheme = EditorView.theme({
    "&": {
      backgroundColor: "#12121a", // dark-800
      color: "#d1d5db", // gray-300
      height: "100%",
      fontSize: "1rem",
    },
    ".cm-content": {
      caretColor: "#f59e0b", // accent-primary
      fontFamily: "'JetBrains Mono', monospace",
      padding: "0.75rem 1rem",
    },
    ".cm-cursor": {
      borderLeftColor: "#f59e0b",
    },
    "&.cm-focused": {
      outline: "none",
    },
    ".cm-gutters": {
      backgroundColor: "#12121a", // dark-800
      color: "#6b7280", // gray-500
      border: "none",
    },
    ".cm-activeLineGutter": {
      backgroundColor: "transparent",
      color: "#f59e0b",
    },
  }, { dark: true });

  return (
    <div className={`relative border border-dark-600 bg-dark-800 rounded-lg overflow-hidden focus-within:border-accent-primary transition-colors ${className || ''}`}>
      <CodeMirror
        value={value}
        height="100%"
        theme={customTheme}
        extensions={[
          vim(), 
          markdown(),
          EditorView.lineWrapping,
        ]}
        onChange={onChange}
        placeholder={placeholder}
        autoFocus={autoFocus}
        basicSetup={{
          lineNumbers: true,
          foldGutter: false,
          highlightActiveLine: false,
        }}
        className="h-full"
      />
      <div className="absolute bottom-1 right-2 text-xs text-gray-500 pointer-events-none opacity-50">
        Vim Mode
      </div>
    </div>
  );
}
