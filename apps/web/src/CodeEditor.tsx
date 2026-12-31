import CodeMirror from "@uiw/react-codemirror";
import { javascript } from "@codemirror/lang-javascript";
import { oneDark } from "@codemirror/theme-one-dark";

const extensions = [javascript({ typescript: true })];

export default function CodeEditor({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  return <CodeMirror value={value} height="390px" theme={oneDark} extensions={extensions}
    basicSetup={{ lineNumbers: true, foldGutter: true, highlightActiveLine: true }}
    onChange={onChange} />;
}
