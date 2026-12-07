"""Write and stage Vietnamese stories for drawing videos.

Drawing analysis owns drawing-versus-lesson matching. Until it supplies that decision, the
story planner uses ``plan._plot_input`` to protect against applying a pinned lesson to the wrong
subject. For a mismatch, the plot writer follows the adult idea, uses facts grounded in the drawing,
and records ``LESSON_NOT_FOLLOWED``. An empty Teacher direction uses the same warning.

The learning contract stores ``part`` at scene level with its fact. Sentences use the scene's
existing stage, background and prop fields.
"""
