==================================================
TODO List:
1. Refactor Codes Till now.
2. Make Final Response for all API separated so that the API Docs look different
3. For error case do the same
4. Fix the send mail API and handle the error properly add transaction if send  mail failed the otp also dont need to be saved.
5. Add time takes calculation.
6. Chaeck if the error logs are working properly. Add the message in the logs as well. Also make the error log structure better.
7. Fix the PGAdmin issue as the DB was not seen. => DONE
8. Also make rate limiting per endpoint (path) instead of per IP globally? That way /auth/otp/request can have stricter limits than general API.
==================================================



==================================================
DATABASE_URL=postgresql+asyncpg://aiuser:shiladitya@localhost:5432/aiinterview

DB Name: aiinterview
DB User: aiuser
DB Password: shiladitya

==================================================
The Respones JSON should be like this =>
Success Response =>

{
  "success": true,
  "status": "success",
  "code": 200,
  "message": "Paginated verses fetched successfully",
  "data": {
    "result": [
      {
        "id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
        "...": "some data",
        "created_at": "2025-08-21T08:05:50.330Z",
        "last_modified_at": "2025-08-21T08:05:50.330Z",
        "is_active": true
      }
    ]
  },
  "meta": {
    "pagination": {
      "total_count": 31,
      "page_count": 4,
      "current_page": 1,
      "limit": 10,
      "offset": 0,
      "has_next": true
    },
    "request_id": "e4a1c9b0-45ef-4fd1-9f89-23de42c13b90",
    "api_version": "v1",
    "timestamp": "2025-08-21T08:05:50.330Z",
    "execution_time_ms": 12
  }
}


Error Response =>
{
  "success": false,
  "status": "error",
  "code": 400,
  "message": "Some Readable Error Message" {can be dynamic},
  "data": null,
  "meta": {
    "errors": [ => Exact errors
      {
        "field": "chapter_id",
        "message": "Chapter ID is required"
      }
    ],
    "request_id": "f8c1b3e0-2a6b-4bd9-8ef9-9824f401b7c9", => Can be null
    "api_version": "v1", => dynamic
    "timestamp": "2025-08-21T08:06:50.330Z", 
    "execution_time_ms": 3 =>  Can be null 
  }
}
==================================================