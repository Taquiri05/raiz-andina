from marshmallow import Schema, fields, validate


class ConversacionSchema(Schema):
    mensaje = fields.Str(required=True, validate=validate.Length(min=1, max=480))
    sede_id = fields.Int(load_default=None, allow_none=True, strict=True, validate=validate.Range(min=1))
    conversacion = fields.Str(load_default=None, allow_none=True, validate=validate.Regexp(r"\A[A-Za-z0-9_-]{43}\Z"))
