import { useRef, useEffect } from "react";
import {
  EditorView,
  keymap,
  lineNumbers,
  highlightActiveLine,
  highlightActiveLineGutter,
  placeholder,
} from "@codemirror/view";
import { EditorState } from "@codemirror/state";
import {
  history,
  defaultKeymap,
  historyKeymap,
  indentWithTab,
} from "@codemirror/commands";
import { sql, SQLite, PostgreSQL, MySQL } from "@codemirror/lang-sql";
import {
  HighlightStyle,
  syntaxHighlighting,
  bracketMatching,
} from "@codemirror/language";
import {
  autocompletion,
  completionKeymap,
  closeBrackets,
  closeBracketsKeymap,
} from "@codemirror/autocomplete";
import { tags } from "@lezer/highlight";
import { Table, Target, Detail } from "./types";

const colors = HighlightStyle.define([
  { tag: tags.keyword, color: "var(--keyword)", fontWeight: 600 },
  {
    tag: [
      tags.standard(tags.name),
      tags.typeName,
      tags.function(tags.variableName),
    ],
    color: "var(--blue)",
  },
  { tag: tags.string, color: "var(--green)" },
  { tag: tags.number, color: "var(--orange)" },
  { tag: tags.comment, color: "var(--soft)", fontStyle: "italic" },
  { tag: [tags.operator, tags.punctuation], color: "var(--muted)" },
]);
type Props = {
  value: string;
  change: (v: string) => void;
  run: () => void;
  save: () => void;
  tables: Table[];
  dialect: Target["dialect"];
  error?: Detail;
};
export default function Editor(props: Props) {
  const mount = useRef<HTMLDivElement>(null);
  const latest = useRef(props);
  latest.current = props;
  const view = useRef<EditorView | null>(null);
  const { dialect, tables, value, error } = props;
  useEffect(() => {
    const v = new EditorView({
      parent: mount.current!,
      state: EditorState.create({
        doc: latest.current.value,
        extensions: [
          lineNumbers(),
          highlightActiveLine(),
          highlightActiveLineGutter(),
          history(),
          bracketMatching(),
          closeBrackets(),
          EditorView.contentAttributes.of({
            "aria-label": "SQL editor",
            spellcheck: "false",
          }),
          placeholder("Write a SELECT query or ask Pilot AI…"),
          sql({
            dialect: { sqlite: SQLite, postgres: PostgreSQL, mysql: MySQL }[
              dialect
            ],
            schema: Object.fromEntries(
              tables.map((t) => [t.name, t.columns.map((c) => c.name)]),
            ),
          }),
          syntaxHighlighting(colors),
          autocompletion(),
          keymap.of([
            {
              key: "Mod-Enter",
              run: () => {
                latest.current.run();
                return true;
              },
            },
            {
              key: "Mod-s",
              run: () => {
                latest.current.save();
                return true;
              },
            },
            ...closeBracketsKeymap,
            ...completionKeymap,
            ...defaultKeymap,
            ...historyKeymap,
            indentWithTab,
          ]),
          EditorView.updateListener.of((tr) => {
            if (tr.docChanged) latest.current.change(tr.state.doc.toString());
          }),
        ],
      }),
    });
    view.current = v;
    return () => {
      v.destroy();
      view.current = null;
    };
  }, [tables, dialect]);
  useEffect(() => {
    const v = view.current;
    if (v && v.state.doc.toString() !== value)
      v.dispatch({
        changes: { from: 0, to: v.state.doc.length, insert: value },
      });
  }, [value]);
  useEffect(() => {
    const v = view.current;
    if (v && error?.line && error.line <= v.state.doc.lines) {
      const line = v.state.doc.line(error.line);
      const pos = Math.min(line.to, line.from + (error.column || 1) - 1);
      const word = v.state.wordAt(pos);
      v.dispatch({
        selection: { anchor: word?.from ?? pos, head: word?.to ?? pos },
        scrollIntoView: true,
      });
    }
  }, [error]);
  return <div className="editor" ref={mount} />;
}
