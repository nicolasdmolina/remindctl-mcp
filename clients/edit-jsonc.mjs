import { parse, modify, applyEdits } from 'jsonc-parser';

let input = '';
for await (const chunk of process.stdin) input += chunk;
const request = JSON.parse(input);
const errors = [];
const value = parse(request.text, errors, { allowTrailingComma: true });
if (errors.length) throw new Error('Invalid client JSON/JSONC');
if (request.path) {
  const edits = modify(request.text, request.path, request.value, {
    formattingOptions: { insertSpaces: true, tabSize: 2 },
  });
  process.stdout.write(JSON.stringify({ value, text: applyEdits(request.text, edits) }));
} else {
  process.stdout.write(JSON.stringify({ value }));
}
