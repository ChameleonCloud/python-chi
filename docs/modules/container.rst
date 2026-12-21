.. _container-module:

=============
chi.container
=============

Run a command
-------------

Select your CHI@Edge project and replace ``my-container`` with the name
or ID of a running container. This example prints the working directory
inside the container.

.. code-block:: python

   import chi
   from chi.container import get_container

   chi.use_site("CHI@Edge")
   device = get_container("my-container")
   if device is None:
       raise LookupError("No container named my-container")

   result = device.run(["pwd"], check=True)
   print(result.stdout.decode().strip())

``run()`` waits for the command to finish. The result contains the integer
exit code in ``result.returncode``. By default, ``result.stdout`` and
``result.stderr`` hold the output and diagnostics separately as bytes.

With ``check=True``, a nonzero exit raises ``zunclient.exceptions.CommandFailed``.
Inspect the exception's ``returncode`` and ``stderr`` for details. Omit
``check=True`` to handle a nonzero exit yourself.

Pass a list to preserve spaces in arguments. A string such as ``"ls -l"``
also works. For shell syntax, invoke a shell explicitly with a command
such as ``["sh", "-c", "ls | wc -l"]``.

If the session ends without an exit code, the client raises
``zunclient.exceptions.SessionError``. Check whether the command took
effect before retrying.

Existing code can keep using ``output, status = device.execute("pwd")``.
It returns stdout followed by stderr as text and a status string such
as ``"0"``. With ``run()``, compare ``result.returncode`` to the integer ``0``.

Use local files for input and output
------------------------------------

Suppose you have a local file named ``samples.txt`` with one sample per
line. This example runs ``sort`` in the container and saves the sorted
lines on the machine running Python. Open both files in binary mode.

.. code-block:: python

   with open("samples.txt", "rb") as samples, open("sorted.txt", "wb") as output:
       result = device.run(["sort"], stdin=samples, stdout=output, check=True)

The client writes each chunk of output to ``sorted.txt`` as it arrives,
so ``result.stdout`` is ``None``. It captures ``result.stderr`` in memory
unless you also redirect it. Opening ``sorted.txt`` for writing replaces
any previous contents. A failed command can leave partial output.

API reference
-------------

.. automodule:: chi.container
   :members:
